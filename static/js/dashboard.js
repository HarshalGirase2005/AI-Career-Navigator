document.addEventListener("DOMContentLoaded", () => {
    // DOM Elements
    const navIntake = document.getElementById("nav-intake");
    const navConsole = document.getElementById("nav-console");
    const navDashboard = document.getElementById("nav-dashboard");

    const intakeSection = document.getElementById("intake-section");
    const consoleSection = document.getElementById("console-section");
    const dashboardSection = document.getElementById("dashboard-section");

    const intakeForm = document.getElementById("intake-form");
    const dropZone = document.getElementById("drop-zone");
    const fileInput = document.getElementById("resume-upload");
    const resumeTextarea = document.getElementById("resume-text");
    const submitBtn = document.getElementById("btn-submit-intake");

    const terminalLogs = document.getElementById("terminal-logs");
    const clearLogsBtn = document.getElementById("clear-logs-btn");
    const resetDbBtn = document.getElementById("btn-reset-db");
    const engineStatus = document.getElementById("engine-status");

    // Dynamic Result Elements
    const summaryUserName = document.getElementById("summary-user-name");
    const summaryCurrentRole = document.getElementById("summary-current-role");
    const summaryTargetRole = document.getElementById("summary-target-role");
    const summaryMatchRate = document.getElementById("summary-match-rate");
    const summaryGapCount = document.getElementById("summary-gap-count");
    
    const roadmapTimeline = document.getElementById("roadmap-timeline");
    const roadmapSteps = document.getElementById("roadmap-timeline-steps");
    const matchingSkillsTags = document.getElementById("matching-skills-tags");
    const missingSkillsTags = document.getElementById("missing-skills-tags");
    const jobsListContainer = document.getElementById("jobs-list-container");
    const coursesListContainer = document.getElementById("courses-list-container");
    const optimizedSummaryText = document.getElementById("optimized-summary-text");
    const optimizationSuggestionsList = document.getElementById("optimization-suggestions-list");

    // Agent Node Elements
    const nodes = {
        intake: document.getElementById("node-intake"),
        advisor: document.getElementById("node-advisor"),
        gap: document.getElementById("node-gap"),
        matcher: document.getElementById("node-matcher"),
        optimizer: document.getElementById("node-optimizer"),
    };

    let logPollInterval = null;
    let loggedIds = new Set();

    // Check Ollama status on startup
    checkSystemStatus();

    // =====================================================================
    // NAVIGATION
    // =====================================================================
    function switchTab(targetSection, activeNav) {
        [intakeSection, consoleSection, dashboardSection].forEach(section => {
            section.classList.remove("active");
        });
        [navIntake, navConsole, navDashboard].forEach(nav => {
            nav.classList.remove("active");
        });

        targetSection.classList.add("active");
        activeNav.classList.add("active");
    }

    navIntake.addEventListener("click", (e) => {
        e.preventDefault();
        switchTab(intakeSection, navIntake);
    });

    navConsole.addEventListener("click", (e) => {
        e.preventDefault();
        switchTab(consoleSection, navConsole);
    });

    navDashboard.addEventListener("click", (e) => {
        e.preventDefault();
        if (!navDashboard.classList.contains("disabled")) {
            switchTab(dashboardSection, navDashboard);
        } else {
            showToast("Submit profile to unlock Dashboard analytics");
        }
    });

    // =====================================================================
    // DRAG AND DROP RESUME UPLOAD
    // =====================================================================
    ["dragenter", "dragover"].forEach(eventName => {
        dropZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            dropZone.classList.add("hover");
        }, false);
    });

    ["dragleave", "drop"].forEach(eventName => {
        dropZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            dropZone.classList.remove("hover");
        }, false);
    });

    dropZone.addEventListener("drop", (e) => {
        const dt = e.dataTransfer;
        const files = dt.files;
        handleFiles(files);
    });

    fileInput.addEventListener("change", (e) => {
        handleFiles(fileInput.files);
    });

    function handleFiles(files) {
        if (files.length > 0) {
            const file = files[0];
            if (file.type === "text/plain" || file.name.endsWith(".txt")) {
                const reader = new FileReader();
                reader.onload = (e) => {
                    resumeTextarea.value = e.target.result;
                    showToast(`Resume uploaded: ${file.name}`);
                };
                reader.readAsText(file);
            } else {
                showToast("Error: Only .txt resumes are supported offline");
            }
        }
    }

    // =====================================================================
    // PIPELINE SUBMISSION
    // =====================================================================
    intakeForm.addEventListener("submit", async (e) => {
        e.preventDefault();

        const name = document.getElementById("user-name").value.trim();
        const currentRole = document.getElementById("current-role").value.trim();
        const targetRole = document.getElementById("target-role").value.trim();
        const resumeText = resumeTextarea.value.trim();

        // 1. Enter Loading State
        submitBtn.classList.add("loading");
        submitBtn.disabled = true;
        navDashboard.classList.add("disabled");

        // Clear terminal & reset agent nodes
        terminalLogs.innerHTML = "";
        loggedIds.clear();
        resetAgentNodes();
        appendTerminalLine("[System] Initializing Multi-Agent Analysis pipeline...", "system");

        // Switch to console view automatically
        switchTab(consoleSection, navConsole);

        // Start log polling
        startLogPolling();

        try {
            // Rerun DB clear logs
            await fetch("/api/clear_logs", { method: "POST" });

            const response = await fetch("/api/run_pipeline", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    name: name,
                    current_role: currentRole,
                    target_role: targetRole,
                    resume_text: resumeText
                })
            });

            const result = await response.json();

            if (response.ok) {
                // Done! Update UI nodes
                setAllNodesDone();
                appendTerminalLine("[System] Multi-Agent Pipeline Completed successfully!", "agent-success");
                
                // Load result data into dashboard
                populateDashboard(result);
                
                // Stop log polling & unlock dashboard tab
                clearInterval(logPollInterval);
                navDashboard.classList.remove("disabled");
                
                // Wait 1.5 seconds and switch to dashboard
                setTimeout(() => {
                    switchTab(dashboardSection, navDashboard);
                    showToast("Dashboard analytics updated!");
                }, 1500);

            } else {
                appendTerminalLine(`[Error] Pipeline Execution Failed: ${result.error}`, "error");
                clearInterval(logPollInterval);
            }
        } catch (err) {
            appendTerminalLine(`[Error] Network error during execution: ${err.message}`, "error");
            clearInterval(logPollInterval);
        } finally {
            submitBtn.classList.remove("loading");
            submitBtn.disabled = false;
        }
    });

    // =====================================================================
    // LOG POLLING & AGENT GRAPH STATE MANAGEMENT
    // =====================================================================
    function startLogPolling() {
        if (logPollInterval) clearInterval(logPollInterval);
        
        logPollInterval = setInterval(async () => {
            try {
                const res = await fetch("/api/logs");
                const data = await res.json();
                if (data.logs) {
                    processLogs(data.logs);
                }
            } catch (err) {
                console.error("Log fetch error:", err);
            }
        }, 600);
    }

    function processLogs(logs) {
        logs.forEach(log => {
            if (!loggedIds.has(log.id)) {
                loggedIds.add(log.id);
                
                // Append line based on action type
                let styleClass = "agent-log";
                if (log.action.includes("Error")) styleClass = "error";
                else if (log.action.includes("Complete")) styleClass = "agent-success";
                else if (log.action.includes("Fallback") || log.action.includes("Start")) styleClass = "agent-thought";

                appendTerminalLine(`[${log.agent_name}] ${log.action}: ${log.message}`, styleClass);
                
                // Update graph nodes based on active agent
                updateAgentGraph(log.agent_name, log.action);
            }
        });
    }

    function updateAgentGraph(agentName, action) {
        resetAgentNodesExceptActive();

        if (agentName === "Intake Agent") {
            setNodeState("intake", "active");
        } else if (agentName === "Career Advisor Agent") {
            setNodeState("intake", "done");
            setNodeState("advisor", "active");
        } else if (agentName === "Skill Gap Agent") {
            setNodeState("intake", "done");
            setNodeState("advisor", "done");
            setNodeState("gap", "active");
        } else if (agentName === "Job Matcher Agent") {
            setNodeState("intake", "done");
            setNodeState("advisor", "done");
            setNodeState("gap", "done");
            setNodeState("matcher", "active");
        } else if (agentName === "Resume Optimizer Agent") {
            setNodeState("intake", "done");
            setNodeState("advisor", "done");
            setNodeState("gap", "done");
            setNodeState("matcher", "done");
            setNodeState("optimizer", "active");
        }
    }

    function setNodeState(nodeKey, state) {
        const el = nodes[nodeKey];
        if (!el) return;
        
        el.classList.remove("active", "done");
        if (state === "active") el.classList.add("active");
        if (state === "done") el.classList.add("done");
    }

    function resetAgentNodes() {
        Object.keys(nodes).forEach(key => {
            nodes[key].classList.remove("active", "done");
        });
    }

    function resetAgentNodesExceptActive() {
        // Keep states but ensure correct transition logic
    }

    function setAllNodesDone() {
        Object.keys(nodes).forEach(key => {
            nodes[key].classList.remove("active");
            nodes[key].classList.add("done");
        });
    }

    function appendTerminalLine(text, className) {
        const line = document.createElement("div");
        line.className = `terminal-line ${className}`;
        line.innerText = text;
        terminalLogs.appendChild(line);
        terminalLogs.scrollTop = terminalLogs.scrollHeight;
    }

    // =====================================================================
    // RENDER RESULTS TO DASHBOARD
    // =====================================================================
    function populateDashboard(data) {
        // Summary
        summaryUserName.innerText = `Navigator Plan for ${data.user_name}`;
        summaryCurrentRole.innerText = data.current_role;
        summaryTargetRole.innerText = data.target_role;

        // Statistics
        let maxMatch = 0;
        if (data.job_matches && data.job_matches.length > 0) {
            maxMatch = data.job_matches[0].match_percentage;
        }
        summaryMatchRate.innerText = `${maxMatch}%`;
        
        const missingCount = data.skill_gaps.missing_skills.length;
        summaryGapCount.innerText = missingCount;

        // Career roadmap
        roadmapTimeline.innerText = data.career_path.timeline;
        roadmapSteps.innerHTML = "";
        data.career_path.steps.forEach((step, idx) => {
            const stepItem = document.createElement("div");
            stepItem.className = "timeline-item";
            stepItem.innerHTML = `
                <div class="timeline-dot"></div>
                <div class="timeline-content">
                    <p>${step}</p>
                </div>
            `;
            roadmapSteps.appendChild(stepItem);
        });

        // Skill alignment
        matchingSkillsTags.innerHTML = "";
        data.skill_gaps.matching_skills.forEach(skill => {
            const tag = document.createElement("span");
            tag.className = "skill-tag match";
            tag.innerText = skill;
            matchingSkillsTags.appendChild(tag);
        });

        missingSkillsTags.innerHTML = "";
        data.skill_gaps.missing_skills.forEach(skill => {
            const tag = document.createElement("span");
            tag.className = "skill-tag gap";
            tag.innerText = skill;
            missingSkillsTags.appendChild(tag);
        });

        if (data.skill_gaps.matching_skills.length === 0) {
            matchingSkillsTags.innerHTML = "<span class='status-desc'>No matching skills extracted yet.</span>";
        }
        if (data.skill_gaps.missing_skills.length === 0) {
            missingSkillsTags.innerHTML = "<span class='status-desc'>Perfect match! No gaps found.</span>";
        }

        // Job listings
        jobsListContainer.innerHTML = "";
        if (data.job_matches && data.job_matches.length > 0) {
            data.job_matches.forEach(job => {
                const jobCard = document.createElement("div");
                jobCard.className = "job-card";
                
                // Match badge class
                let matchClass = "low";
                if (job.match_percentage >= 75) matchClass = "high";
                else if (job.match_percentage >= 40) matchClass = "medium";

                jobCard.innerHTML = `
                    <div class="job-header">
                        <div class="job-title-group">
                            <h4>${job.title}</h4>
                            <span class="job-company">${job.company}</span>
                        </div>
                        <span class="job-match-badge ${matchClass}">${job.match_percentage}% Match</span>
                    </div>
                    <p class="job-desc">${job.description}</p>
                    <div class="job-skills-match" style="margin-top: 0.25rem;">
                        <span class="job-tags-label">Matches:</span>
                        ${job.matching_skills.map(s => `<span class="skill-tag match" style="font-size:0.7rem; padding:0.15rem 0.4rem;">${s}</span>`).join(" ")}
                    </div>
                    <div class="job-footer">
                        <span>📍 ${job.location}</span>
                        <span>💰 ${job.salary}</span>
                    </div>
                `;
                jobsListContainer.appendChild(jobCard);
            });
        } else {
            jobsListContainer.innerHTML = "<p class='status-desc'>No job matches found in database.</p>";
        }

        // Recommended learning paths
        coursesListContainer.innerHTML = "";
        if (data.courses && data.courses.length > 0) {
            data.courses.forEach(course => {
                const courseCard = document.createElement("div");
                courseCard.className = "course-card";
                courseCard.innerHTML = `
                    <div class="course-info">
                        <h4>${course.title}</h4>
                        <span class="course-provider">${course.provider}</span>
                    </div>
                    <a href="${course.url}" target="_blank" class="btn-course-link">View Course</a>
                `;
                coursesListContainer.appendChild(courseCard);
            });
        } else {
            coursesListContainer.innerHTML = "<p class='status-desc'>No learning suggestions needed. You match perfectly!</p>";
        }

        // Resume optimizer suggestions
        optimizedSummaryText.innerText = data.resume_optimization.optimized_summary;
        optimizationSuggestionsList.innerHTML = "";
        data.resume_optimization.suggestions.forEach(s => {
            const bullet = document.createElement("li");
            bullet.innerText = s;
            optimizationSuggestionsList.appendChild(bullet);
        });
    }

    // =====================================================================
    // CORE SYSTEM & DATABASE HANDLERS
    // =====================================================================
    async function checkSystemStatus() {
        try {
            // Ping Ollama via agent endpoint or basic python API
            const logsRes = await fetch("/api/logs");
            if (logsRes.ok) {
                // If endpoint responds, system is ready
                // Let's call direct endpoint check inside agents or let fallback default
                engineStatus.innerText = "Offline Engines Ready";
            }
        } catch {
            engineStatus.innerText = "Fallback Engine Running";
        }
    }

    clearLogsBtn.addEventListener("click", async () => {
        try {
            const res = await fetch("/api/clear_logs", { method: "POST" });
            if (res.ok) {
                terminalLogs.innerHTML = "";
                appendTerminalLine("[System] Console logs cleared.", "system");
                loggedIds.clear();
                showToast("Console logs cleared");
            }
        } catch (err) {
            showToast("Error clearing logs");
        }
    });

    resetDbBtn.addEventListener("click", async () => {
        if (confirm("Reset current profile, matching history, and restart navigator intake?")) {
            try {
                const res = await fetch("/api/clear_db", { method: "POST" });
                if (res.ok) {
                    // Reset forms & variables
                    intakeForm.reset();
                    resumeTextarea.value = "";
                    fileInput.value = "";
                    resetAgentNodes();
                    
                    // Lock dashboard & go back to intake tab
                    navDashboard.classList.add("disabled");
                    switchTab(intakeSection, navIntake);
                    showToast("Database database cleared successfully.");
                }
            } catch (err) {
                showToast("Error resetting database");
            }
        }
    });

    // Toast Alert display
    function showToast(message) {
        const toast = document.getElementById("toast");
        toast.innerText = message;
        toast.className = "toast show";
        setTimeout(() => {
            toast.className = toast.className.replace("show", "");
        }, 3000);
    }
});
