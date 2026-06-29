import json
import sys
import os

# Add current directory to path so database module can be imported
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import database

# Try importing FastMCP from mcp.server.fastmcp
try:
    from mcp.server.fastmcp import FastMCP
except ImportError:
    # If the mcp library isn't fully installed or available, we can mock it
    class FastMCP:
        def __init__(self, name):
            self.name = name
            self.tools = {}
        def tool(self):
            def decorator(func):
                self.tools[func.__name__] = func
                return func
            return decorator
        def run(self):
            print(f"Running mock MCP Server '{self.name}' on stdio.")
            for line in sys.stdin:
                try:
                    req = json.loads(line)
                    method = req.get("method")
                    params = req.get("params", {})
                    if method in self.tools:
                        res = self.tools[method](**params)
                        print(json.dumps({"result": res}))
                    else:
                        print(json.dumps({"error": "Method not found"}))
                except Exception as e:
                    print(json.dumps({"error": str(e)}))
                sys.stdout.flush()

# Initialize FastMCP Server
mcp = FastMCP("AICareerNavigatorServer")

@mcp.tool()
def search_jobs(skills: str) -> str:
    """
    Search for jobs matching the user's skills.
    skills: Comma-separated list of skills (e.g. 'Python, React, SQL')
    Returns: JSON string with job details, match percentages, matching/missing skills.
    """
    try:
        skills_list = [s.strip() for s in skills.split(",") if s.strip()]
        jobs = database.search_jobs(skills_list)
        return json.dumps(jobs, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)})

@mcp.tool()
def get_career_path(current_role: str, target_role: str) -> str:
    """
    Retrieve steps, timeline, and suggestions for transitioning between roles.
    current_role: The user's current role
    target_role: The role the user wants to transition to
    Returns: JSON string containing career pathway details.
    """
    try:
        path = database.get_career_path(current_role, target_role)
        if path:
            return json.dumps(path, indent=2)
        else:
            # Generate a custom path suggestion dynamically
            steps = (
                f"1. Conduct research on {target_role} standard duties.\n"
                f"2. Build relevant projects combining your {current_role} experience with new skills.\n"
                f"3. Revise your resume to emphasize transferable analytical skills.\n"
                f"4. Apply to entry/intermediate openings for {target_role}."
            )
            return json.dumps({
                "from_role": current_role,
                "to_role": target_role,
                "steps": steps,
                "timeline": "6-12 Months (Estimated)"
            }, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)})

@mcp.tool()
def get_learning_resources(missing_skills: str) -> str:
    """
    Get course recommendations for a set of missing skills.
    missing_skills: Comma-separated list of skill names (e.g. 'Machine Learning, Docker')
    Returns: JSON list of courses/recommendations.
    """
    try:
        skills_list = [s.strip() for s in missing_skills.split(",") if s.strip()]
        courses = database.get_recommendations(skills_list)
        return json.dumps(courses, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)})

@mcp.tool()
def save_user_career_profile(name: str, current_role: str, target_role: str, resume_text: str, skills: str) -> str:
    """
    Save the user profile and extracted skills to SQLite.
    skills: Comma-separated list of extracted skill names
    Returns: JSON dict containing user_id or error.
    """
    try:
        skills_list = [s.strip() for s in skills.split(",") if s.strip()]
        user_id = database.save_profile(name, current_role, target_role, resume_text, skills_list)
        return json.dumps({"status": "success", "user_id": user_id})
    except Exception as e:
        return json.dumps({"status": "error", "error": str(e)})

@mcp.tool()
def log_agent_thought(agent_name: str, action: str, message: str) -> str:
    """
    Log an agent's step, thought, or interaction for live monitoring on the web console.
    """
    try:
        database.log_agent_action(agent_name, action, message)
        return json.dumps({"status": "success"})
    except Exception as e:
        return json.dumps({"status": "error", "error": str(e)})

@mcp.tool()
def get_all_agent_logs() -> str:
    """
    Fetch all logged agent activities.
    """
    try:
        logs = database.get_agent_logs()
        return json.dumps(logs)
    except Exception as e:
        return json.dumps({"error": str(e)})

if __name__ == "__main__":
    # Ensure DB exists
    database.init_db()
    
    # Run server
    if "FastMCP" in globals() and not os.environ.get("MOCK_MCP"):
        mcp.run()
    else:
        # Custom mock runner
        mock_server = FastMCP("AICareerNavigatorServer")
        mock_server.run()
