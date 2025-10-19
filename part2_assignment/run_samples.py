
## `run_samples.py`

#This is a helper script to run test cases from a directory (e.g., `samples/`) as suggested by the `RUN.MD` example. You would need to create a `samples/` directory with `.in.json` and `.out.json` files.
#```python
import sys
import os
import subprocess
import json

def run_test(command, input_file):
    """Runs a command with input from a file and returns the output JSON."""
    with open(input_file, 'r') as f:
        input_data = f.read()
    
    try:
        process = subprocess.run(
            command,
            input=input_data,
            capture_output=True,
            text=True,
            shell=True,
            timeout=2.0 # Enforce 2s timeout [cite: 7, 251]
        )
        
        if process.returncode != 0:
            print(f"  ERROR: Process failed with code {process.returncode}")
            print(f"  STDERR: {process.stderr}")
            return None, False

        # Check for extra prints [cite: 3, 249]
        if process.stderr:
             print(f"  WARNING: STDERR was not empty: {process.stderr}")

        return json.loads(process.stdout), True

    except json.JSONDecodeError:
        print(f"  ERROR: Output was not valid JSON.")
        print(f"  STDOUT: {process.stdout}")
        return None, False
    except subprocess.TimeoutExpired:
        print(f"  ERROR: Process timed out (> 2 seconds).")
        return None, False

def compare_json(expected, actual):
    """Compares two JSON objects."""
    # This is a simple equality check.
    # A more robust check would handle float tolerances.
    return expected == actual

def main():
    if len(sys.argv) != 3:
        print("Usage: python run_samples.py \"<factory_cmd>\" \"<belts_cmd>\"")
        sys.exit(1)

    factory_cmd = sys.argv[1]
    belts_cmd = sys.argv[2]
    
    # Assume samples are in a 'samples/' directory
    sample_dir = 'samples'
    if not os.path.isdir(sample_dir):
        print(f"Error: '{sample_dir}/' directory not found.")
        print("Please create it and add test cases like 'factory_1.in.json' and 'factory_1.out.json'")
        return

    print("--- Running Factory Samples ---")
    run_samples_for(factory_cmd, sample_dir, "factory")
    
    print("\n--- Running Belts Samples ---")
    run_samples_for(belts_cmd, sample_dir, "belts")

def run_samples_for(command, sample_dir, prefix):
    test_files = [f for f in os.listdir(sample_dir) if f.startswith(prefix) and f.endswith('.in.json')]
    
    if not test_files:
        print(f"No test files found with prefix '{prefix}' in '{sample_dir}/'")
        return

    for in_file_name in sorted(test_files):
        in_file_path = os.path.join(sample_dir, in_file_name)
        out_file_name = in_file_name.replace('.in.json', '.out.json')
        out_file_path = os.path.join(sample_dir, out_file_name)
        
        print(f"Test: {in_file_name}")

        if not os.path.exists(out_file_path):
            print(f"  SKIP: No corresponding output file '{out_file_name}' found.")
            continue
            
        actual_json, success = run_test(command, in_file_path)
        
        if not success:
            print(f"  FAIL: Test execution failed.")
            continue
            
        with open(out_file_path, 'r') as f:
            expected_json = json.load(f)
            
        if compare_json(expected_json, actual_json):
            print(f"  PASS: Output matches '{out_file_name}'.")
        else:
            print(f"  FAIL: Output does not match '{out_file_name}'.")
            print("  EXPECTED:", json.dumps(expected_json))
            print("  ACTUAL:  ", json.dumps(actual_json))

if __name__ == "__main__":
    main()