import json
import re
import sys
import os
import requests

# Add current directory to path so database and mcp_server can be imported
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import database

OLLAMA_URL = "http://localhost:11434/api/generate"
DEFAULT_MODEL = "gemma2"

def check_ollama_status():
    """Checks if Ollama is running and responsive."""
    try:
        # Check standard port with a short timeout
        response = requests.get("http://localhost:11434/", timeout=2)
        return response.status_code == 200
    except Exception:
        return False

def query_ollama(prompt, system_instruction=None, json_format=True):
    """Queries local Ollama instance for agent reasoning."""
    if system_instruction:
        full_prompt = f"System Instruction: {system_instruction}\n\nUser Prompt: {prompt}"
    else:
        full_prompt = prompt

    payload = {
        "model": DEFAULT_MODEL,
        "prompt": full_prompt,
        "stream": False
    }
    if json_format:
        payload["format"] = "json"

    try:
        response = requests.post(OLLAMA_URL, json=payload, timeout=10)
        if response.status_code == 200:
            res_content = response.json().get("response", "")
            if json_format:
                return json.loads(res_content)
            return res_content
    except Exception as e:
        database.log_agent_action("System", "Error", f"Ollama query failed: {str(e)}. Falling back to local NLP.")
    return None

# =====================================================================
# AGENT DELEGATES (OLLAMA & HEURISTIC FALLBACKS)
# =====================================================================

class BaseAgent:
    def __init__(self, name, description):
        self.name = name
        self.description = description

    def log(self, action, message):
        database.log_agent_action(self.name, action, message)

class IntakeAgent(BaseAgent):
    def __init__(self):
        super().__init__("Intake Agent", "Extracts user skills and experience from resumes.")

    def run(self, resume_text, current_role, target_role):
        self.log("Start Intake Parsing", f"Parsing resume details for target role: {target_role}")
        
        # 1. Try Ollama first
        if check_ollama_status():
            self.log("Ollama Status", "Local LLM detected. Initiating extraction.")
            prompt = (
                "Extract the following details from this resume text as JSON:\n"
                "{\n"
                "  \"name\": \"extracted name or 'User' if not found\",\n"
                "  \"skills\": [\"list of technical or professional skills found in resume\"]\n"
                "}\n"
                f"Resume Content:\n{resume_text}"
            )
            llm_res = query_ollama(prompt)
            if llm_res and isinstance(llm_res, dict) and "skills" in llm_res:
                name = llm_res.get("name", "User")
                skills = llm_res.get("skills", [])
                self.log("Extraction Completed (LLM)", f"Extracted {len(skills)} skills for user: {name}.")
                return {"name": name, "skills": skills}

        # 2. Heuristic Fallback
        self.log("Fallback Activated", "Using local regex matcher to parse resume.")
        
        # Extract name heuristic (usually first line of text)
        lines = [line.strip() for line in resume_text.split("\n") if line.strip()]
        name = "User"
        if lines:
            # Simple heuristic: first line length less than 40 chars
            if len(lines[0]) < 40 and not any(kw in lines[0].lower() for kw in ["resume", "cv", "experience", "education"]):
                name = lines[0]

        # Scan for known skills in database
        conn = database.get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM skills")
        all_skills = [row["name"] for row in cursor.fetchall()]
        conn.close()

        extracted_skills = []
        for skill in all_skills:
            # Word boundary regex search
            pattern = r'\b' + re.escape(skill.lower()) + r'\b'
            if re.search(pattern, resume_text.lower()):
                extracted_skills.append(skill)

        # Basic text search for common variants
        if "sql" in resume_text.lower() and "SQL & Databases" not in extracted_skills:
            extracted_skills.append("SQL & Databases")
        if ("git" in resume_text.lower() or "github" in resume_text.lower()) and "Git & CI/CD" not in extracted_skills:
            extracted_skills.append("Git & CI/CD")
        if "python" in resume_text.lower() and "Python" not in extracted_skills:
            extracted_skills.append("Python")

        if not extracted_skills:
            # Default fallback skills if nothing is matched
            extracted_skills = ["Python", "HTML & CSS"]

        self.log("Extraction Completed (Heuristic)", f"Extracted {len(extracted_skills)} skills for user: {name}.")
        return {"name": name, "skills": extracted_skills}

class CareerAdvisorAgent(BaseAgent):
    def __init__(self):
        super().__init__("Career Advisor Agent", "Provides career roadmap paths and timelines.")

    def run(self, current_role, target_role):
        self.log("Analyzing Career Path", f"Mapping transition from '{current_role}' to '{target_role}'")
        
        # 1. Check SQLite direct paths
        db_path = database.get_career_path(current_role, target_role)
        if db_path:
            self.log("Career Path Found (DB)", f"Matched pre-seeded career transition pathway.")
            return {
                "from_role": db_path["from_role"],
                "to_role": db_path["to_role"],
                "steps": db_path["steps"].split("\n"),
                "timeline": db_path["timeline"]
            }

        # 2. Try Ollama for custom path
        if check_ollama_status():
            self.log("Ollama Status", "Local LLM mapping custom career roadmap.")
            prompt = (
                f"Provide a structured career transition roadmap from '{current_role}' to '{target_role}'.\n"
                "Return the response in JSON format with fields:\n"
                "{\n"
                "  \"steps\": [\"step 1\", \"step 2\", \"step 3\", \"step 4\"],\n"
                "  \"timeline\": \"estimated timeframe (e.g. 6-12 Months)\"\n"
                "}"
            )
            llm_res = query_ollama(prompt)
            if llm_res and isinstance(llm_res, dict) and "steps" in llm_res:
                self.log("Career Path Generated (LLM)", "Generated customized steps and timeline.")
                return {
                    "from_role": current_role,
                    "to_role": target_role,
                    "steps": llm_res["steps"],
                    "timeline": llm_res.get("timeline", "6-12 Months")
                }

        # 3. Fallback Heuristics
        self.log("Fallback Activated", "Using static transition logic.")
        steps = [
            f"Build core foundational skills required for {target_role}.",
            f"Create 2-3 portfolio projects demonstrating application of these skills.",
            f"Optimize your resume and online profile to emphasize transferable experience from {current_role}.",
            f"Network with professionals in the {target_role} field and apply for transition roles."
        ]
        return {
            "from_role": current_role,
            "to_role": target_role,
            "steps": steps,
            "timeline": "6-9 Months (Estimated)"
        }

class SkillGapAgent(BaseAgent):
    def __init__(self):
        super().__init__("Skill Gap Agent", "Identifies skill deficiencies and recommends courses.")

    def run(self, current_skills, target_role):
        self.log("Analyzing Gaps", f"Comparing user skills against {target_role} expectations.")
        
        # Fetch expected skills based on target role
        target_role_lower = target_role.lower()
        
        # Mappings of roles to standard skills
        role_skills_map = {
            "junior python developer": ["Python", "SQL & Databases", "API Design", "Git & CI/CD"],
            "data scientist": ["Python", "SQL & Databases", "Machine Learning", "Git & CI/CD"],
            "ai research engineer": ["Python", "Machine Learning", "Deep Learning", "System Design"],
            "frontend software engineer": ["HTML & CSS", "JavaScript", "React", "Git & CI/CD"],
            "full stack developer": ["Python", "SQL & Databases", "React", "HTML & CSS", "JavaScript", "API Design", "Git & CI/CD"],
            "associate product manager": ["Product Strategy", "Git & CI/CD", "SQL & Databases"],
            "security analyst / pentester": ["Network Security", "Penetration Testing", "Python", "SQL & Databases"]
        }

        # Find closest match or get all skills from jobs matching that role
        expected_skills = []
        for role, skills in role_skills_map.items():
            if role in target_role_lower or target_role_lower in role:
                expected_skills = skills
                break

        if not expected_skills:
            # Query database for jobs with similar titles to see what skills are requested
            conn = database.get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT required_skills FROM jobs WHERE LOWER(title) LIKE ?", (f"%{target_role.strip().lower()}%",))
            rows = cursor.fetchall()
            conn.close()
            
            job_skills = set()
            for row in rows:
                for s in row["required_skills"].split(","):
                    if s.strip():
                        job_skills.add(s.strip())
            expected_skills = list(job_skills)

        # Fallback default expected skills if nothing matched
        if not expected_skills:
            expected_skills = ["Python", "SQL & Databases", "Git & CI/CD", "System Design"]

        user_skills_set = {s.lower().strip() for s in current_skills}
        matching_skills = [s for s in expected_skills if s.lower().strip() in user_skills_set]
        missing_skills = [s for s in expected_skills if s.lower().strip() not in user_skills_set]

        self.log("Gap Results", f"Matching: {len(matching_skills)}, Missing: {len(missing_skills)}")

        # Fetch courses/learning resources for missing skills
        courses = database.get_recommendations(missing_skills)
        self.log("Recommendations Loaded", f"Retrieved {len(courses)} courses to bridge the gaps.")

        return {
            "expected_skills": expected_skills,
            "matching_skills": matching_skills,
            "missing_skills": missing_skills,
            "courses": courses
        }

class JobMatcherAgent(BaseAgent):
    def __init__(self):
        super().__init__("Job Matcher Agent", "Matches user profile with active SQLite job opportunities.")

    def run(self, user_skills):
        self.log("Evaluating Jobs", f"Matching user profile with local job openings database.")
        matched_jobs = database.search_jobs(user_skills)
        self.log("Matching Complete", f"Found {len(matched_jobs)} job listings matched.")
        return matched_jobs

class ResumeOptimizerAgent(BaseAgent):
    def __init__(self):
        super().__init__("Resume Optimizer Agent", "Suggests improvements to resumes for specific roles.")

    def run(self, resume_text, target_role, missing_skills):
        self.log("Optimizing Resume", f"Generating adjustments for '{target_role}' using keywords: {missing_skills}")
        
        # 1. Try Ollama
        if check_ollama_status() and missing_skills:
            self.log("Ollama Status", "Local LLM synthesizing custom resume modifications.")
            prompt = (
                f"You are a professional resume writer. Review this resume and optimize it for the target role: '{target_role}'.\n"
                f"Specifically suggest how to incorporate these missing skills: {', '.join(missing_skills)}.\n"
                "Return the response in JSON format with fields:\n"
                "{\n"
                "  \"suggestions\": [\"suggestion 1\", \"suggestion 2\", \"suggestion 3\"],\n"
                "  \"optimized_summary\": \"a rewritten professional summary paragraph for the top of the resume\"\n"
                "}\n"
                f"Resume Content:\n{resume_text}"
            )
            llm_res = query_ollama(prompt)
            if llm_res and isinstance(llm_res, dict) and "suggestions" in llm_res:
                return {
                    "suggestions": llm_res["suggestions"],
                    "optimized_summary": llm_res.get("optimized_summary", "Professional summary successfully optimized.")
                }

        # 2. Heuristic Fallback
        self.log("Fallback Activated", "Formulating standard optimization checklists.")
        suggestions = []
        if missing_skills:
            suggestions.append(f"Add a dedicated 'Technical Projects' section to demonstrate practical knowledge of: {', '.join(missing_skills)}.")
            for skill in missing_skills:
                suggestions.append(f"Incorporate the keyword '{skill}' into your skills grid and describe any related self-study courses completed.")
        else:
            suggestions.append("Your skills match the target role perfectly! Consider refining impact verbs in your work history (e.g., 'Led', 'Optimized', 'Designed').")

        suggestions.append("Ensure your contact details, GitHub links, and portfolios are clearly readable at the very top of your resume.")
        suggestions.append(f"Quantify your past achievements (e.g., 'Improved database query speeds by 25%') to align with {target_role} metrics.")

        summary = f"Highly motivated professional transitioning into a {target_role} role. Offering strong background in transferable technical skills, with hands-on project experience in core systems. Proven ability to quickly learn new frameworks and apply them to solve business-critical problems."

        return {
            "suggestions": suggestions,
            "optimized_summary": summary
        }

# =====================================================================
# COORDINATOR LOOP
# =====================================================================

def run_agent_pipeline(user_name, current_role, target_role, resume_text):
    """
    Orchestrates the entire multi-agent process and returns the unified result.
    """
    database.clear_agent_logs()
    
    # 1. Intake Agent
    intake_agent = IntakeAgent()
    intake_res = intake_agent.run(resume_text, current_role, target_role)
    name = intake_res.get("name", user_name)
    user_skills = intake_res.get("skills", [])

    # 2. Career Advisor Agent
    career_agent = CareerAdvisorAgent()
    career_res = career_agent.run(current_role, target_role)

    # 3. Skill Gap Agent
    gap_agent = SkillGapAgent()
    gap_res = gap_agent.run(user_skills, target_role)

    # 4. Job Matcher Agent
    matcher_agent = JobMatcherAgent()
    job_res = matcher_agent.run(user_skills)

    # 5. Resume Optimizer Agent
    optimizer_agent = ResumeOptimizerAgent()
    optimizer_res = optimizer_agent.run(resume_text, target_role, gap_res["missing_skills"])

    # 6. Save Profile in Database via SQLite
    database.save_profile(name, current_role, target_role, resume_text, user_skills)

    # Assemble final report
    report = {
        "user_name": name,
        "current_role": current_role,
        "target_role": target_role,
        "skills": user_skills,
        "career_path": career_res,
        "skill_gaps": {
            "expected_skills": gap_res["expected_skills"],
            "matching_skills": gap_res["matching_skills"],
            "missing_skills": gap_res["missing_skills"]
        },
        "courses": gap_res["courses"],
        "job_matches": job_res[:5],  # top 5 jobs
        "resume_optimization": optimizer_res
    }

    # Log successful pipeline execution
    database.log_agent_action("System", "Complete", "Multi-Agent sequence executed successfully. Report generated.")
    return report

if __name__ == "__main__":
    database.init_db()
    test_resume = """
    John Doe
    Software Enthusiast
    Skills: Python, JavaScript, HTML, CSS.
    Experience: Built basic calculator scripts in Python. Designed custom portfolios with HTML/CSS.
    """
    print("Running test agent pipeline...")
    result = run_agent_pipeline("John Doe", "Junior Python Developer", "Data Scientist", test_resume)
    print("\nResult summary:")
    print(f"User: {result['user_name']}")
    print(f"Extracted Skills: {result['skills']}")
    print(f"Skill Gaps: {result['skill_gaps']}")
    print(f"Recommended Courses: {[c['title'] for c in result['courses']]}")
    print(f"Job Matches: {[j['title'] for j in result['job_matches']]}")
