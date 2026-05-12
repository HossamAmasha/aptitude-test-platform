const API_BASE_URL = "http://127.0.0.1:8000";

// Start page button
const startTestBtn = document.getElementById("startTestBtn");
if (startTestBtn) {
    startTestBtn.addEventListener("click", () => {
        window.location.href = "register.html";
    });
}

// Registration form
const registerForm = document.getElementById("registerForm");
if (registerForm) {
    registerForm.addEventListener("submit", async (event) => {
        event.preventDefault();

        const formMessage = document.getElementById("formMessage");
        formMessage.textContent = "";

        const formData = {
            full_name: document.getElementById("full_name").value.trim(),
            contact_number: document.getElementById("contact_number").value.trim(),
            email: document.getElementById("email").value.trim(),
            class_year: document.getElementById("class_year").value || null,
            home_address: document.getElementById("home_address").value.trim()
        };

        try {
            const response = await fetch(`${API_BASE_URL}/candidates`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(formData)
            });

            const data = await response.json();

            if (!response.ok) {
                msg = data.detail[0].msg
                msg = msg.replace("Value error, ", "")
                formMessage.textContent = msg || "Registration failed.";
                return;
            }

            localStorage.setItem("candidate_id", data.candidate_id);
            window.location.href = "test.html";
        } catch (error) {
            formMessage.textContent = "Could not connect to the server.";
            console.error("Registration error:", error);
        }
    });
}

// ---------- Test page ----------
const questionText = document.getElementById("questionText");
const optionsContainer = document.getElementById("optionsContainer");
const progressText = document.getElementById("progressText");
const progressFill = document.getElementById("progressFill");
const testMessage = document.getElementById("testMessage");
const nextBtn = document.getElementById("nextBtn");
const submitBtn = document.getElementById("submitBtn");
// Timer
const timerDisplay = document.getElementById("timerDisplay");

let timerInterval = null;
let isSubmitting = false;


let candidateId = localStorage.getItem("candidate_id");
let questions = [];
let savedAnswers = {};
let currentQuestionIndex = 0;
let sessionData = null;

if (questionText && optionsContainer) {
    initializeTestPage();
}

async function initializeTestPage() {
    if (!candidateId) {
        window.location.href = "register.html";
        return;
    }

    try {
        const [questionsRes, answersRes, sessionRes] = await Promise.all([
            fetch(`${API_BASE_URL}/questions`),
            fetch(`${API_BASE_URL}/candidate/${candidateId}/answers`),
            fetch(`${API_BASE_URL}/candidate/${candidateId}/session`)
        ]);

        if (!questionsRes.ok || !answersRes.ok || !sessionRes.ok) {
            throw new Error("Failed to load test data");
        }

        questions = await questionsRes.json();
        const answersArray = await answersRes.json();
        sessionData = await sessionRes.json();

        savedAnswers = {};
        for (const answer of answersArray) {
            savedAnswers[answer.question_id] = answer.selected_option;
        }

        currentQuestionIndex = Math.max(0, (sessionData.last_question_index || 1) - 1);

        if (sessionData.status !== "in_progress") {
            localStorage.removeItem("candidate_id");
            window.location.href = "complete.html";
            return;
        }

        renderQuestion();
        attachNavigationEvents();
        startTimer(sessionData.end_time);
    } catch (error) {
        console.error("Test initialization error:", error);
        testMessage.textContent = "Failed to load test data.";
    }
}

function renderQuestion() {
    if (!questions.length) return;

    const currentQuestion = questions[currentQuestionIndex];
    questionText.textContent = currentQuestion.question_text;
    progressText.textContent = `Q ${currentQuestionIndex + 1} of ${questions.length}`;

    const percent = ((currentQuestionIndex + 1) / questions.length) * 100;
    progressFill.style.width = `${percent}%`;

    optionsContainer.innerHTML = "";

    const options = [
        { key: "A", text: currentQuestion.option_a },
        { key: "B", text: currentQuestion.option_b },
        { key: "C", text: currentQuestion.option_c },
        { key: "D", text: currentQuestion.option_d }
    ];

    const selectedAnswer = savedAnswers[currentQuestion.id] || "";

    for (const option of options) {
        const label = document.createElement("label");
        label.className = "option-label";

        const input = document.createElement("input");
        input.type = "radio";
        input.name = "answer_option";
        input.value = option.key;
        input.checked = selectedAnswer === option.key;

        input.addEventListener("change", async () => {
            await saveAnswer(currentQuestion.id, option.key);

            testMessage.textContent = "";

        });

        const span = document.createElement("span");
        span.textContent = `${option.key}. ${option.text}`;

        label.appendChild(input);
        label.appendChild(span);
        optionsContainer.appendChild(label);
    }


    const isLastQuestion = currentQuestionIndex === questions.length - 1;
    nextBtn.style.display = isLastQuestion ? "none" : "inline-block";
    submitBtn.style.display = isLastQuestion ? "inline-block" : "none";

}

async function saveAnswer(questionId, selectedOption) {
    testMessage.textContent = "";

    try {
        const response = await fetch(`${API_BASE_URL}/answers`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                candidate_id: Number(candidateId),
                question_id: questionId,
                selected_option: selectedOption
            })
        });

        const data = await response.json();

        if (!response.ok) {
            if (data.detail && data.detail.toLowerCase().includes("time is over")) {
                await autoSubmitTest();
                return;
            }

            testMessage.textContent = data.detail || "Failed to save answer.";
            return;
        }

        savedAnswers[questionId] = selectedOption;
    } catch (error) {
        console.error("Save answer error:", error);
        testMessage.textContent = "Could not save answer.";
    }
}

async function updateProgress(newIndex) {
    try {
        const response = await fetch(`${API_BASE_URL}/candidate/${candidateId}/session/progress`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                last_question_index: newIndex + 1
            })
        });

        const data = await response.json();

        if (!response.ok) {
            if (data.detail && data.detail.toLowerCase().includes("time is over")) {
                await autoSubmitTest();
                return false;
            }

            testMessage.textContent = data.detail || "Failed to update progress.";
            return false;
        }

        return true;
    } catch (error) {
        console.error("Progress update error:", error);
        testMessage.textContent = "Could not update progress.";
        return false;
    }
}

function attachNavigationEvents() {
    nextBtn.addEventListener("click", async () => {
        const currentQuestion = questions[currentQuestionIndex];
        const hasAnsweredCurrentQuestion = !!savedAnswers[currentQuestion.id];

        if (!hasAnsweredCurrentQuestion) {
            testMessage.textContent = "Please answer this question before continuing.";
            return;
        }

        testMessage.textContent = "";


        if (currentQuestionIndex < questions.length - 1) {
            const newIndex = currentQuestionIndex + 1;
            const updated = await updateProgress(newIndex);
            if (updated) {
                currentQuestionIndex = newIndex;
                renderQuestion();
            }
        }
    });

    submitBtn.addEventListener("click", async () => {
        const currentQuestion = questions[currentQuestionIndex];
        const hasAnsweredCurrentQuestion = !!savedAnswers[currentQuestion.id];

        if (!hasAnsweredCurrentQuestion) {
            testMessage.textContent = "Please answer this question before submitting.";
            return;
        }

        await submitTest();
    });
}

async function submitTest() {
    if (isSubmitting) return;
    isSubmitting = true;

    try {
        const response = await fetch(`${API_BASE_URL}/submit-test`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                candidate_id: Number(candidateId)
            })
        });

        const data = await response.json();

        if (!response.ok) {
            testMessage.textContent = data.detail || "Failed to submit test.";
            isSubmitting = false;
            return;
        }

        localStorage.removeItem("candidate_id");
        window.location.href = "complete.html";
    } catch (error) {
        console.error("Submit test error:", error);
        testMessage.textContent = "Could not submit test.";
        isSubmitting = false;
    }
}


function startTimer(endTimeString) {
    if (!timerDisplay) return;

    if (timerInterval) {
        clearInterval(timerInterval);
    }

    function updateTimer() {
        const endTime = new Date(endTimeString.replace(" ", "T")).getTime();
        const now = new Date().getTime();
        const remainingMs = endTime - now;

        if (remainingMs <= 0) {
            timerDisplay.textContent = "00:00";
            clearInterval(timerInterval);
            autoSubmitTest();
            return;
        }

        const totalSeconds = Math.floor(remainingMs / 1000);
        const minutes = Math.floor(totalSeconds / 60);
        const seconds = totalSeconds % 60;

        timerDisplay.textContent =
            `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
    }

    updateTimer();
    timerInterval = setInterval(updateTimer, 1000);
}

async function autoSubmitTest() {
    if (isSubmitting) return;
    isSubmitting = true;

    testMessage.textContent = "Time is over. Submitting test...";

    try {
        const response = await fetch(`${API_BASE_URL}/submit-test`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                candidate_id: Number(candidateId)
            })
        });

        const data = await response.json();

        if (!response.ok && data.detail !== "Test already submitted") {
            testMessage.textContent = data.detail || "Auto-submit failed.";
            isSubmitting = false;
            return;
        }

        localStorage.removeItem("candidate_id");
        window.location.href = "complete.html";
    } catch (error) {
        console.error("Auto-submit error:", error);
        testMessage.textContent = "Could not auto-submit test.";
        isSubmitting = false;
    }
}


// ---------- Result page ----------

const resultsTable = document.getElementById("resultsTable");
const detailTable = document.getElementById("detailTable");

if (resultsTable) {
    loadAllResults();
}

if (detailTable) {
    loadCandidateResultDetail();
}

async function loadAllResults() {
    const resultsMessage = document.getElementById("resultsMessage");
    const tbody = resultsTable.querySelector("tbody");

    try {
        const response = await fetch(`${API_BASE_URL}/results`);
        const data = await response.json();

        if (!response.ok) {
            resultsMessage.textContent = data.detail || "Failed to load results.";
            return;
        }

        tbody.innerHTML = "";

        for (const item of data) {
            const row = document.createElement("tr");

            row.innerHTML = `
                <td>${item.full_name}</td>
                <td>${item.email}</td>
                <td>${item.contact_number}</td>
                <td>${item.class_year || "-"}</td>
                <td>${item.status}</td>
                <td>${item.total_score ?? "-"}</td>
                <td>${item.time_taken_minutes != null ? item.time_taken_minutes + " min" : "-"}</td>
                <td><a class="view-btn" href="result-detail.html?candidate_id=${item.candidate_id}">View</a></td>
            `;

            tbody.appendChild(row);
        }
    } catch (error) {
        console.error("Load results error:", error);
        resultsMessage.textContent = "Could not load results.";
    }
}

async function loadCandidateResultDetail() {
    const detailMessage = document.getElementById("detailMessage");
    const candidateInfo = document.getElementById("candidateInfo");
    const tbody = detailTable.querySelector("tbody");

    const params = new URLSearchParams(window.location.search);
    const candidateId = params.get("candidate_id");

    if (!candidateId) {
        detailMessage.textContent = "Candidate ID is missing.";
        return;
    }

    try {
        const response = await fetch(`${API_BASE_URL}/results/${candidateId}`);
        const data = await response.json();

        if (!response.ok) {
            detailMessage.textContent = data.detail || "Failed to load candidate detail.";
            return;
        }

        candidateInfo.innerHTML = `
            <p><strong>Name:</strong> ${data.full_name}</p>
            <p><strong>Email:</strong> ${data.email}</p>
            <p><strong>Phone:</strong> ${data.contact_number}</p>
            <p><strong>Class/Year:</strong> ${data.class_year || "-"}</p>
            <p><strong>Address:</strong> ${data.home_address}</p>
            <p><strong>Status:</strong> ${data.status}</p>
            <p><strong>Total Score:</strong> ${data.total_score ?? "-"}</p>
            <p><strong>Time Taken:</strong> ${data.time_taken_minutes != null ? data.time_taken_minutes + " min" : "-"}</p>
        `;

        tbody.innerHTML = "";

        for (const item of data.answers) {
            const row = document.createElement("tr");

            row.innerHTML = `
                <td>${item.question_no}</td>
                <td>${item.question_text}</td>
                <td>${item.candidate_answer || "-"}</td>
                <td>${item.correct_answer}</td>
                <td class="${item.is_correct ? "correct" : "wrong"}">${item.is_correct ? "Correct" : "Wrong"}</td>
            `;

            tbody.appendChild(row);
        }
    } catch (error) {
        console.error("Load candidate detail error:", error);
        detailMessage.textContent = "Could not load candidate detail.";
    }
}