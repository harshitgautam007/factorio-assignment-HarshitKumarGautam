import sys
import json
import cvxpy as cp
import numpy as np

def solve_factory():
    """
    Solves the factory steady-state problem by modeling it as a linear program.
    """
    try:
        data = json.load(sys.stdin)
    except json.JSONDecodeError:
        print(json.dumps({"status": "error", "message": "Invalid JSON input"}), file=sys.stderr)
        return

    # --- 1. Data Extraction and Preprocessing ---
    machines_data = data['machines']
    recipes_data = data['recipes']
    modules_data = data.get('modules', {})
    limits_data = data['limits']
    target_data = data['target']

    recipe_names = sorted(recipes_data.keys())
    machine_types = sorted(machines_data.keys())
    
    all_items = set()
    for r_data in recipes_data.values():
        all_items.update(r_data.get('in', {}).keys())
        all_items.update(r_data.get('out', {}).keys())
    all_items.update(limits_data.get('raw_supply_per_min', {}).keys())
    item_names = sorted(list(all_items))
    
    item_map = {name: i for i, name in enumerate(item_names)}
    recipe_map = {name: i for i, name in enumerate(recipe_names)}
    num_recipes = len(recipe_names)
    num_items = len(item_names)

    eff_crafts_per_min = {}
    eff_prod_multiplier = {}
    recipe_to_machine = {}

    for r_name in recipe_names:
        r_data = recipes_data[r_name]
        m_name = r_data['machine']
        recipe_to_machine[r_name] = m_name
        
        m_data = machines_data[m_name]
        mod_data = modules_data.get(m_name, {})
        
        base_speed = m_data['crafts_per_min']
        speed_mod = 1 + mod_data.get('speed', 0)
        time_s = r_data['time_s']
        
        eff_crafts_per_min[r_name] = (base_speed * speed_mod * 60) / time_s
        eff_prod_multiplier[r_name] = 1 + mod_data.get('prod', 0)

    # --- 2. Build Item Balance Matrix (A) ---
    # Rows correspond to items, columns to recipes.
    # A[i, j] = net production of item i by one craft of recipe j.
    # A = [[0] * num_recipes for _ in range(num_items)]
    A = np.zeros((num_items, num_recipes))
    for j, r_name in enumerate(recipe_names):
        r_data = recipes_data[r_name]
        prod_mult = eff_prod_multiplier[r_name]
        
        for item, qty in r_data.get('in', {}).items():
            A[item_map[item]][j] -= qty
        for item, qty in r_data.get('out', {}).items():
            A[item_map[item]][j] += qty * prod_mult

    # --- 3. First LP: Check Feasibility for Target Rate ---
    x = cp.Variable(num_recipes, name="crafts_per_min_rates")
    
    # Base constraints
    constraints = [x >= 0]
    
    # # Item balance constraints
    # balance_vector = [0] * num_items
    # target_item_idx = item_map[target_data['item']]
    # balance_vector[target_item_idx] = target_data['rate_per_min']
    # # constraints.append(A @ x == balance_vector)
    # constraints.append(A @ x == np.array(balance_vector))

    # Item balance constraints
    raw_caps = limits_data.get('raw_supply_per_min', {})
    target_item_idx = item_map[target_data['item']]

    balance_expr = A @ x

    for i, item_name in enumerate(item_names):
        if i == target_item_idx:
            # Target item: must be produced at the exact rate
            constraints.append(balance_expr[i] == target_data['rate_per_min'])
        elif item_name in raw_caps:
            # Raw item: can only be consumed (net production <= 0)
            constraints.append(balance_expr[i] <= 0)
        else:
            # Intermediate item: must be perfectly balanced
            constraints.append(balance_expr[i] == 0)
    
    # Machine capacity constraints
    max_machines = limits_data.get('max_machines', {})
    for m_name in machine_types:
        if m_name in max_machines:
            usage_expr = sum(x[recipe_map[r_name]] / eff_crafts_per_min[r_name]
                             for r_name in recipe_names if recipe_to_machine[r_name] == m_name)
            constraints.append(usage_expr <= max_machines[m_name])

    # Raw material supply constraints
    raw_caps = limits_data.get('raw_supply_per_min', {})
    for item_name, cap in raw_caps.items():
        if item_name in item_map:
            # Net production must be <= 0. Consumption (-net_prod) must be <= cap.
            constraints.append(-(A @ x)[item_map[item_name]] <= cap)

    # Objective: Minimize total machines
    total_machines_expr = sum(x[j] / eff_crafts_per_min[r_name] for j, r_name in enumerate(recipe_names))
    objective = cp.Minimize(total_machines_expr)
    
    prob = cp.Problem(objective, constraints)
    prob.solve(solver=cp.ECOS, verbose=False)

    # --- 4. Process Solution or Handle Infeasibility ---
    if prob.status in [cp.OPTIMAL, cp.OPTIMAL_INACCURATE]:
        # crafts = {r_name: x.value[i] if x.value[i] > 1e-9 else 0.0 for i, r_name in enumerate(recipe_names)}
        crafts = {r_name: float(x.value[i]) if x.value[i] > 1e-9 else 0.0 for i, r_name in enumerate(recipe_names)}
        
        machine_counts = {m_name: 0.0 for m_name in machine_types}
        for r_name, count in crafts.items():
             m_name = recipe_to_machine[r_name]
             machine_counts[m_name] += count / eff_crafts_per_min[r_name]

        raw_consumption = {}
        final_balance = A @ x.value
        for item_name in raw_caps.keys():
            consumption = -final_balance[item_map[item_name]]
            if consumption > 1e-9:
                # raw_consumption[item_name] = consumption
                raw_consumption[item_name] = float(consumption)
        
        output = {
            "status": "ok",
            "per_recipe_crafts_per_min": crafts,
            # "per_machine_counts": {k:v for k,v in machine_counts.items() if v > 1e-9},
            "per_machine_counts": {k: float(v) for k,v in machine_counts.items() if v > 1e-9},
            "raw_consumption_per_min": raw_consumption
        }
    else:
        # --- 5. Second LP: Find Max Feasible Rate ---
        target_rate_var = cp.Variable(name="max_target_rate")
        max_rate_constraints = [x >= 0, target_rate_var >= 0]
        
        balance_expr = A @ x
        for i, item_name in enumerate(item_names):
            if i == target_item_idx:
                max_rate_constraints.append(balance_expr[i] == target_rate_var)
            elif item_name not in raw_caps: # Intermediate goods
                max_rate_constraints.append(balance_expr[i] == 0)

        # Add machine and raw constraints again, storing them for bottleneck analysis
        machine_con_dict = {}
        for m_name in machine_types:
            if m_name in max_machines:
                usage_expr = sum(x[recipe_map[r_name]] / eff_crafts_per_min[r_name]
                                 for r_name in recipe_names if recipe_to_machine[r_name] == m_name)
                c = usage_expr <= max_machines[m_name]
                machine_con_dict[f"{m_name} cap"] = c
                max_rate_constraints.append(c)

        raw_con_dict = {}
        for item_name, cap in raw_caps.items():
            if item_name in item_map:
                c = -balance_expr[item_map[item_name]] <= cap
                raw_con_dict[f"{item_name} supply"] = c
                max_rate_constraints.append(c)

        max_rate_prob = cp.Problem(cp.Maximize(target_rate_var), max_rate_constraints)
        max_rate_prob.solve(solver=cp.ECOS, verbose=False)
        
        # max_feasible_rate = target_rate_var.value if target_rate_var.value is not None else 0.0
        max_feasible_rate = float(target_rate_var.value) if target_rate_var.value is not None else 0.0
        
        hints = []
        # Use dual values to find binding constraints (bottlenecks)
        for name, constr in {**machine_con_dict, **raw_con_dict}.items():
            if constr.dual_value is not None and constr.dual_value > 1e-6:
                hints.append(name)
        
        output = {
            "status": "infeasible",
            "max_feasible_target_per_min": max_feasible_rate,
            "bottleneck_hint": sorted(list(set(hints)))
        }

    print(json.dumps(output, indent=2))

if __name__ == '__main__':
    solve_factory()