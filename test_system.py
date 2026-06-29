import unittest
import os
import sys
import json
import sqlite3

# Add current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import database
import agents
import mcp_server

class TestAICareerNavigator(unittest.TestCase):

    def setUp(self):
        # Ensure DB is initialized before each test
        database.init_db()

    def test_database_seeding(self):
        """Verify that the database is populated with seeded skills, jobs, courses, and career paths."""
        conn = database.get_db_connection()
        cursor = conn.cursor()

        # Check skills count
        cursor.execute("SELECT COUNT(*) as count FROM skills")
        skills_count = cursor.fetchone()["count"]
        self.assertGreater(skills_count, 0, "Database should have seeded skills.")

        # Check jobs count
        cursor.execute("SELECT COUNT(*) as count FROM jobs")
        jobs_count = cursor.fetchone()["count"]
        self.assertGreater(jobs_count, 0, "Database should have seeded jobs.")

        # Check courses count
        cursor.execute("SELECT COUNT(*) as count FROM courses")
        courses_count = cursor.fetchone()["count"]
        self.assertGreater(courses_count, 0, "Database should have seeded courses.")

        # Check career paths count
        cursor.execute("SELECT COUNT(*) as count FROM career_paths")
        paths_count = cursor.fetchone()["count"]
        self.assertGreater(paths_count, 0, "Database should have seeded career paths.")

        conn.close()

    def test_profile_saving_and_retrieval(self):
        """Verify user profile saving and retrieval with extracted skills."""
        user_id = database.save_profile(
            name="Alice Smith",
            current_role="Frontend Software Engineer",
            target_role="Full Stack Developer",
            resume_text="React developer with CSS and Javascript skills",
            skills_list=["React", "HTML & CSS", "JavaScript"]
        )
        self.assertIsNotNone(user_id, "User ID should be returned upon saving.")

        profile = database.get_profile(user_id)
        self.assertIsNotNone(profile, "Profile should be retrievable.")
        self.assertEqual(profile["name"], "Alice Smith")
        self.assertEqual(profile["current_role"], "Frontend Software Engineer")
        self.assertEqual(profile["target_role"], "Full Stack Developer")
        
        # Verify skills are mapped
        skill_names = [s["name"] for s in profile["skills"]]
        self.assertIn("React", skill_names)
        self.assertIn("HTML & CSS", skill_names)
        self.assertIn("JavaScript", skill_names)

    def test_job_matching_scores(self):
        """Verify job search returns correct matches and sorting."""
        # Query matching jobs
        matched_jobs = database.search_jobs(["Python", "SQL & Databases", "Git & CI/CD"])
        self.assertGreater(len(matched_jobs), 0, "Should match at least some jobs.")
        
        # Check sorting (highest match percentage first)
        percentages = [j["match_percentage"] for j in matched_jobs]
        self.assertEqual(percentages, sorted(percentages, reverse=True), "Jobs should be sorted by match rate descending.")

    def test_course_recommendations(self):
        """Verify recommendations are retrieved for missing skills."""
        courses = database.get_recommendations(["Python", "Machine Learning"])
        self.assertGreater(len(courses), 0, "Should return course recommendations.")
        
        providers = [c["provider"] for c in courses]
        self.assertTrue(any("Coursera" in p or "DeepLearning.AI" in p for p in providers), "Should recommend standard Python/ML courses.")

    def test_agent_logs(self):
        """Verify agent actions can be logged and cleared."""
        database.clear_agent_logs()
        database.log_agent_action("Test Agent", "Thought", "Running verification tests.")
        
        logs = database.get_agent_logs()
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0]["agent_name"], "Test Agent")
        self.assertEqual(logs[0]["action"], "Thought")
        self.assertEqual(logs[0]["message"], "Running verification tests.")
        
        database.clear_agent_logs()
        logs_after_clear = database.get_agent_logs()
        self.assertEqual(len(logs_after_clear), 0)

    def test_agent_pipeline_execution(self):
        """Test the entire multi-agent pipeline using heuristic fallbacks."""
        resume = """
        Alice Smith
        Experienced Frontend Engineer
        Skills: React, JavaScript, HTML & CSS, Git & CI/CD.
        Built multiple user-facing web applications.
        """
        report = agents.run_agent_pipeline(
            user_name="Alice Smith",
            current_role="Frontend Software Engineer",
            target_role="Full Stack Developer",
            resume_text=resume
        )

        self.assertEqual(report["user_name"], "Alice Smith")
        self.assertIn("React", report["skills"])
        self.assertIn("JavaScript", report["skills"])
        
        # Career path check
        self.assertEqual(report["career_path"]["from_role"], "Frontend Software Engineer")
        self.assertEqual(report["career_path"]["to_role"], "Full Stack Developer")
        self.assertGreater(len(report["career_path"]["steps"]), 0)

        # Skill gaps checking
        self.assertGreater(len(report["skill_gaps"]["matching_skills"]), 0)
        self.assertGreater(len(report["skill_gaps"]["missing_skills"]), 0)

        # Resume recommendations
        self.assertGreater(len(report["resume_optimization"]["suggestions"]), 0)
        self.assertIsNotNone(report["resume_optimization"]["optimized_summary"])

    def test_mcp_tools(self):
        """Test direct query of FastMCP exposed functions."""
        # 1. Test search_jobs tool
        jobs_json = mcp_server.search_jobs("Python, SQL & Databases")
        jobs_list = json.loads(jobs_json)
        self.assertIsInstance(jobs_list, list)
        self.assertGreater(len(jobs_list), 0)

        # 2. Test get_learning_resources tool
        resources_json = mcp_server.get_learning_resources("Python, Machine Learning")
        resources_list = json.loads(resources_json)
        self.assertIsInstance(resources_list, list)

        # 3. Test get_career_path tool
        path_json = mcp_server.get_career_path("Junior Python Developer", "Data Scientist")
        path_dict = json.loads(path_json)
        self.assertEqual(path_dict["from_role"], "Junior Python Developer")
        self.assertEqual(path_dict["to_role"], "Data Scientist")
        self.assertIsNotNone(path_dict["steps"])

if __name__ == "__main__":
    unittest.main()
