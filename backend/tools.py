from pathlib import Path

# 1. Define our locked playpen (the absolute path to sample-repo)
REPO_ROOT = Path("sample-repo").resolve()

def resolve_safe_path(relative_path: str) -> Path:
    """
    Takes a path requested by the AI, resolves it, and ensures 
    it does not escape the REPO_ROOT sandbox.
    """
    # 2. Combine our root folder with the file the AI wants
    requested_path = (REPO_ROOT / relative_path).resolve()
    
    # 3. Check if the final path is actually inside REPO_ROOT
    if not requested_path.is_relative_to(REPO_ROOT):
        raise ValueError(f"Security Alert: Agent attempted to access {requested_path} which is outside the sandbox.")
    
    # 4. If it's safe, hand back the safe Path object
    return requested_path
import subprocess

def list_files() -> list[str]:
    """Returns a list of all files in the sample-repo."""
    # We grab all files but ignore hidden git/cache folders
    files = []
    for file in REPO_ROOT.rglob("*"):
        if file.is_file() and "__pycache__" not in file.parts and ".pytest_cache" not in file.parts:
            # Return the relative path (e.g., 'checkout.py')
            files.append(str(file.relative_to(REPO_ROOT)))
    return files

def read_file(file_path: str) -> str:
    """Reads a file and adds line numbers for the AI's convenience."""
    try:
        safe_path = resolve_safe_path(file_path)
        if not safe_path.exists():
            return f"Error: File '{file_path}' not found."
            
        lines = safe_path.read_text(encoding="utf-8").splitlines()
        # Add line numbers (e.g., "1 | def my_func():")
        numbered_lines = [f"{i + 1} | {line}" for i, line in enumerate(lines)]
        return "\n".join(numbered_lines)
    except Exception as e:
        return f"Error reading file: {str(e)}"

def write_file(file_path: str, content: str) -> str:
    """Overwrites a file with new content."""
    try:
        safe_path = resolve_safe_path(file_path)
        # Create parent directories if they don't exist
        safe_path.parent.mkdir(parents=True, exist_ok=True)
        safe_path.write_text(content, encoding="utf-8")
        return f"Successfully wrote to {file_path}"
    except Exception as e:
        return f"Error writing file: {str(e)}"

def run_tests() -> dict:
    """Runs pytest inside the sandbox and returns the results."""
    try:
        # Run pytest inside the sample-repo directory with a 10-second timeout
        result = subprocess.run(
            ["pytest"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=10
        )
        return {
            "passed": result.returncode == 0,
            "output": result.stdout + result.stderr
        }
    except subprocess.TimeoutExpired:
        return {"passed": False, "output": "Error: Tests timed out after 10 seconds."}
    except Exception as e:
        return {"passed": False, "output": f"Error running tests: {str(e)}"}