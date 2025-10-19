import sys
import json
import networkx as nx

def solve_belts():
    """
    Solves the bounded belts flow problem using a max-flow min-cut algorithm
    on a transformed graph to handle lower bounds and node capacities.
    """
    try:
        data = json.load(sys.stdin)
    except json.JSONDecodeError:
        print(json.dumps({"status": "error", "message": "Invalid JSON input"}), file=sys.stderr)
        return

    G = nx.DiGraph()
    
    # --- 1. Graph Construction and Transformation ---
    graph_data = data['graph']
    nodes_data = data.get('nodes', {})
    
    # Collect all unique node names from edges and node definitions
    all_node_names = set()
    for edge in graph_data:
        all_node_names.add(edge['from'])
        all_node_names.add(edge['to'])
    if 'sources' in nodes_data:
        all_node_names.update(nodes_data['sources'].keys())
    if 'sink' in nodes_data:
        all_node_names.add(nodes_data['sink'])

    # Node Splitting for capacity constraints
    node_map = {}  # Maps original node name to (in_node, out_node)
    for name in sorted(list(all_node_names)):
        node_attrs = nodes_data.get(name, {})
        if 'cap_per_min' in node_attrs:
            v_in, v_out = f"{name}_in", f"{name}_out"
            G.add_edge(v_in, v_out, capacity=node_attrs['cap_per_min'])
            node_map[name] = (v_in, v_out)
        else:
            node_map[name] = (name, name)
            G.add_node(name) # Ensure non-split nodes are added
    
    # Lower Bound Transformation
    demands = {node: 0 for node in G.nodes()}
    lower_bounds = {}

    for edge in graph_data:
        u, v = edge['from'], edge['to']
        lo = edge.get('lo_per_min', 0)
        hi = edge['hi_per_min']

        u_out, v_in = node_map[u][1], node_map[v][0]
        
        G.add_edge(u_out, v_in, capacity=(hi - lo))
        demands[u_out] += lo
        demands[v_in] -= lo
        lower_bounds[(u, v)] = lo

    # Incorporate source supplies and sink demand
    total_supply = 0
    if 'sources' in nodes_data:
        for source, supply in nodes_data['sources'].items():
            s_out = node_map[source][1]
            demands[s_out] -= supply
            total_supply += supply
    
    if 'sink' in nodes_data:
        sink_name = nodes_data['sink']
        s_in = node_map[sink_name][0]
        demands[s_in] += total_supply
    
    # --- 2. Circulation Feasibility Check ---
    SUPER_SOURCE, SUPER_SINK = 's_circ', 't_circ'
    
    total_demand_for_circulation = 0
    for node, d_val in demands.items():
        if d_val > 0: # Net demand
            G.add_edge(SUPER_SOURCE, node, capacity=d_val)
            total_demand_for_circulation += d_val
        elif d_val < 0: # Net supply
            G.add_edge(node, SUPER_SINK, capacity=-d_val)

    # --- 3. Solve Max-Flow and Check ---
    if total_demand_for_circulation == 0:
        flow_value = 0
        flow_dict = {}
    else:
        flow_value, flow_dict = nx.maximum_flow(G, SUPER_SOURCE, SUPER_SINK)

    # Check if all demands were met
    if abs(flow_value - total_demand_for_circulation) < 1e-9:
        # Feasible: reconstruct final flows
        final_flows = []
        for u_orig, v_orig in sorted(lower_bounds.keys()):
            u_out, v_in = node_map[u_orig][1], node_map[v_orig][0]
            
            flow = flow_dict.get(u_out, {}).get(v_in, 0) + lower_bounds[(u_orig, v_orig)]
            if flow > 1e-9:
              final_flows.append({"from": u_orig, "to": v_orig, "flow": flow})
        
        output = {
            "status": "ok",
            "max_flow_per_min": total_supply,
            "flows": final_flows
        }
    else:
        # Infeasible: compute min-cut for hints
        cut_value, partition = nx.minimum_cut(G, SUPER_SOURCE, SUPER_SINK)
        reachable, _ = partition
        
        original_reachable = set()
        for node in reachable:
            if node == SUPER_SOURCE: continue
            if node.endswith('_in') or node.endswith('_out'):
                original_reachable.add(node.rsplit('_', 1)[0])
            else:
                original_reachable.add(node)
                
        output = {
            "status": "infeasible",
            "cut_reachable": sorted(list(original_reachable)),
            "deficit": {
                "demand_balance": total_demand_for_circulation - flow_value,
            }
        }

    print(json.dumps(output, indent=2))

if __name__ == '__main__':
    solve_belts()