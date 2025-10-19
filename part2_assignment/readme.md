# Factory & Belts Assignment - Design Notes

This document details the modeling choices and implementation strategies for the `factory` and `belts` command-line tools.

## Part A: Factory Steady State

### 1. Factory Modeling Choices

The factory steady-state problem is modeled as a **Linear Program (LP)**. The goal is to find a vector of non-negative craft rates $x$ (for each recipe) that satisfies all constraints while minimizing total machine usage. The `cvxpy` library is used to build and solve the LP.

* **Item Balances:** Conservation is enforced using a standard matrix equation `A @ x = b`.
    * $x$ is the vector of craft rates (crafts/min) for each recipe.
    * $A$ is the "net production" matrix, where $A_{ij}$ is the net amount of item $i$ produced by one craft of recipe $j$. Inputs are negative, and outputs (factoring in productivity modules) are positive.
    * $b$ is the demand vector. It is $0$ for all intermediate items (perfect steady state) and $target\_rate$ for the target item.

* **Constraints:**
    1.  **Craft Rates:** $x_r \ge 0$ for all recipes $r$.
    2.  **Raw Consumption:** For each raw item $i$, the net consumption (which is $- (A @ x)_i$) must be less than or equal to its supply cap: $-(A @ x)_i \le raw\_cap_i$.
    3.  **Machine Capacity:** For each machine type $m$, the sum of machines used by all recipes $r$ running on it must not exceed the cap. Machine usage for a recipe $r$ is $x_r / \text{eff\_crafts\_per\_min}(r)$.

* **Module Application:** Module effects are pre-calculated before building the LP. For each recipe, its `eff_crafts_per_min` and `eff_prod_multiplier` are computed once. These effective values are then used to build the $A$ matrix and the machine capacity constraints.

* **Cycles & Byproducts:** These are handled naturally by the LP's steady-state conservation equations. Setting the net production $b_i$ to $0$ for all intermediates ensures that any item produced (even as a byproduct or part of a cycle) is fully consumed by another recipe.

### 2. Objectives and Tie-Breaking

The problem is solved as a single optimization:
**Minimize:** $\sum (x_r / \text{eff\_crafts\_per\_min}(r))$ (Total Machines)
**Subject to:** All balance and capacity constraints.

This formulation directly optimizes for the secondary objective (minimal machines), as any feasible solution found by the LP solver that satisfies the target rate will be the one that also uses the fewest machines. Determinism is ensured by sorting all recipes, items, and machines alphabetically before building the model, ensuring the LP matrix is always identical for the same input.

### 3. Infeasibility Reporting

If the initial LP is "infeasible" (meaning the target rate cannot be met), a **second LP is formulated**.

1.  The target rate constraint is changed from `(A @ x)_{target} = target\_rate` to `(A @ x)_{target} = \text{new\_target\_rate\_var}`.
2.  The objective is changed to **Maximize:** $\text{new\_target\_rate\_var}$.
3.  This new LP finds the maximum possible production rate.
4.  To find the **bottlenecks**, we inspect the `dual_values` (shadow prices) of the constraints from this second LP. Any constraint (e.g., "assembler_1 cap", "iron_ore supply") with a non-zero dual value is a binding constraint, meaning it is actively limiting production. These are reported as the `bottleneck_hint`.

---

## Part B: Belts with Bounds

### 1. Belts Modeling Choices

The problem is a feasible flow problem with edge lower bounds and node capacities. It is solved by transforming the graph into a standard **maximum flow** problem and using the `networkx` library's `maximum_flow` implementation.

* **Node Splitting:** Any node $v$ with a capacity $C$ is split into two nodes, $v_{in}$ and $v_{out}$. All original incoming edges to $v$ now go to $v_{in}$, and all outgoing edges from $v$ now come from $v_{out}$. An edge $(v_{in}, v_{out})$ with capacity $C$ is added to enforce the throughput limit.

* **Lower Bounds Transformation:** The graph is transformed to remove lower bounds. For each edge $(u, v)$ with bounds $[lo, hi]$:
    1.  The edge's capacity in the new graph is set to $hi - lo$.
    2.  A "demand" of $lo$ is created at node $v$ (by subtracting $lo$ from its balance).
    3.  A "supply" of $lo$ is created at node $u$ (by adding $lo$ to its balance).

* **Source/Sink Handling:** Fixed supplies from source nodes and the total demand at the sink node are also added to this balance/demand ledger for each node.

### 2. Feasibility Check Strategy

After transforming the graph, a **circulation feasibility check** is performed.

1.  A new super-source $s_{circ}$ and super-sink $t_{circ}$ are added.
2.  For every node $v$ with a net demand (balance > 0), an edge $(s_{circ}, v)$ is added with capacity equal to the demand.
3.  For every node $v$ with a net supply (balance < 0), an edge $(v, t_{circ})$ is added with capacity equal to the supply.
4.  A max-flow algorithm is run from $s_{circ}$ to $t_{circ}$.
5.  The flow is **feasible if and only if** the resulting max-flow is equal to the total demand (i.e., all demand edges from $s_{circ}$ are saturated).

If feasible, the final flow on an original edge $(u, v)$ is $flow(u_{out}, v_{in}) + lo(u, v)$.

### 3. Infeasibility Certificate

If the max-flow does not saturate the demand, the problem is infeasible. A **min-cut** is computed on this feasibility graph.
* `cut_reachable`: This is the set of nodes reachable from $s_{circ}$ in the residual graph after the max-flow. These nodes represent the "source side" of the bottleneck.
* `deficit`: This is the difference between the total demand and the achieved max-flow, representing the amount of flow that could not be routed.

---

## Numeric Approach & Determinism

* **Solver:** `cvxpy` (with the `ECOS` solver) for Part A; `networkx` for Part B. These are robust, industry-standard libraries.
* **Tolerances:** The assignment's tolerance of 1e-9 is used primarily for filtering output (e.g., not printing a recipe with $0.0$ crafts). The solvers handle internal numeric precision.
* **Determinism:** Ensured by alphabetically sorting all item names, recipe names, and machine names before building any matrices or graphs. This guarantees that the `cvxpy` and `networkx` models are structurally identical for identical inputs, leading to deterministic output.

---

## Failure Modes & Edge Cases

* **Infeasible Raw Supplies/Machine Counts:** These are handled naturally by the LP. If a raw supply cap or machine cap is 0 or too low, the LP solver will correctly find no feasible solution (if that resource is required) and proceed to the infeasibility report, identifying the cap as a bottleneck.
* **Degenerate or Redundant Recipes:** The LP formulation handles this. The objective to minimize total machines will automatically select the most efficient recipe or combination of recipes if multiple redundant options exist.
* **Disconnected Graph Components (Belts):** If the graph is disconnected and a source cannot reach the sink, the max-flow algorithm will fail to find a path. The feasibility check will fail, and the min-cut will correctly identify the disconnected component as the bottleneck.