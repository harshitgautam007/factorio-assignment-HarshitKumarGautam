import subprocess
import json
import os
import pytest

# Get command from environment variable [cite: 281]
BELTS_CMD = os.environ.get("BELTS_CMD")
if not BELTS_CMD:
    pytest.skip("BELTS_CMD environment variable not set", allow_module_level=True)

def run_command(command, input_json):
    """Helper to run the command with JSON input."""
    input_str = json.dumps(input_json)
    process = subprocess.run(
        command,
        input=input_str,
        capture_output=True,
        text=True,
        shell=True,
        timeout=2.0
    )
    assert process.returncode == 0, f"Process failed: {process.stderr}"
    assert process.stderr == "", f"STDERR was not empty: {process.stderr}"
    
    try:
        return json.loads(process.stdout)
    except json.JSONDecodeError:
        pytest.fail(f"Output was not valid JSON. STDOUT: {process.stdout}")

def test_impossible_flow():
    """Tests a simple graph that must be infeasible."""
    
    # Source wants to send 100, but edge cap is 50
    impossible_input = {
      "nodes": {
        "sources": {"s1": 100},
        "sink": "t1"
      },
      "graph": [
        {"from": "s1", "to": "t1", "hi_per_min": 50}
      ]
    }
    
    actual_json = run_command(BELTS_CMD, impossible_input)
    
    assert actual_json.get("status") == "infeasible"
    assert "cut_reachable" in actual_json
    assert "deficit" in actual_json
    assert actual_json["cut_reachable"] == ["t1"]
    assert actual_json["deficit"]["demand_balance"] == pytest.approx(100.0)

def test_node_cap_infeasible():
    """Tests a graph that is infeasible due to a node cap."""
    
    # Source wants to send 100, node 'a' can only handle 50
    node_cap_input = {
      "nodes": {
        "sources": {"s1": 100},
        "sink": "t1",
        "a": {"cap_per_min": 50}
      },
      "graph": [
        {"from": "s1", "to": "a", "hi_per_min": 1000},
        {"from": "a", "to": "t1", "hi_per_min": 1000}
      ]
    }
    
    actual_json = run_command(BELTS_CMD, node_cap_input)
    
    assert actual_json.get("status") == "infeasible"
    # assert actual_json.get("cut_reachable") == ["t1"]
    assert actual_json.get("cut_reachable") == ["a", "t1"]
    assert actual_json.get("deficit", {}).get("demand_balance") == pytest.approx(100.0)