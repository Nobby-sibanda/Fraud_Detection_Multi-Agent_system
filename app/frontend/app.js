const analyzeForm = document.getElementById('analyze-form');
const transactionInput = document.getElementById('transaction-input');
const analyzeButton = document.getElementById('analyze-button');
const progressContainer = document.getElementById('progress-container');
const statusText = document.getElementById('status-text');

const sessionId = 'session-' + Math.random().toString(36).substring(2, 15);

function fillExample(text) {
    transactionInput.value = text;
    transactionInput.focus();
}

function showProgress() {
    transactionInput.disabled = true;
    analyzeButton.disabled = true;
    analyzeButton.innerHTML = 'Analyzing...';
    progressContainer.classList.remove('hidden');
}

function updateStatus(text) {
    statusText.textContent = text;
    document.querySelectorAll('.step').forEach(s => s.classList.remove('active'));

    if (text.toLowerCase().includes('analyz')) {
        document.getElementById('step-analyzer').classList.add('active');
    } else if (text.toLowerCase().includes('scor') || text.toLowerCase().includes('risk')) {
        document.getElementById('step-scorer').classList.add('active');
    } else if (text.toLowerCase().includes('alert') || text.toLowerCase().includes('generat')) {
        document.getElementById('step-alert').classList.add('active');
    }
}

analyzeForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const transaction = transactionInput.value.trim();
    if (!transaction) return;

    showProgress();

    try {
        const response = await fetch('/api/analyze_stream', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                message: `Analyze this transaction for fraud: ${transaction}`,
                session_id: sessionId,
            }),
        });

        if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';

        while (true) {
            const { value, done } = await reader.read();
            if (done) break;
            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split('\n');
            buffer = lines.pop();

            for (const line of lines) {
                if (!line.trim()) continue;
                try {
                    const data = JSON.parse(line);
                    if (data.type === 'progress') {
                        updateStatus(data.text);
                    } else if (data.type === 'result') {
                        localStorage.setItem('currentReport', data.text);
                        window.location.href = '/report.html';
                        return;
                    }
                } catch (err) {
                    console.error('Error parsing JSON:', err, line);
                }
            }
        }
    } catch (error) {
        console.error('Error:', error);
        statusText.textContent = 'Something went wrong. Please refresh and try again.';
    }
});
