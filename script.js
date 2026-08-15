function goToLogin() {
  window.location.href = "login.html";
}

function login() {
  const name = document.getElementById("name").value;
  const email = document.getElementById("email").value;
  const password = document.getElementById("password").value;

  if (!name || !email || !password) {
    alert("Please fill all fields!");
    return;
  }
  window.location.href = "dashboard.html";
}

function translateText() {
  const input = document.getElementById("inputText").value;
  const from = document.getElementById("fromLang").value;
  const to = document.getElementById("toLang").value;
  const output = document.getElementById("outputBox");

  if (!input) {
    alert("Please enter text!");
    return;
  }

  output.innerHTML = `<b>${from} ➜ ${to}</b><br>Translating "${input}"...<br><br><i>Result:</i> <span id="translatedText" style="color:#00ffff">[AI translation output here]</span> <br><br>
  <button onclick="speakText('AI translation output here', '${to}')">🔊 Speak Translation</button>`;
}


// ------------ SPEAKER TTS REAL WORK HERE ------------------
async function speakText(text, lang) {
    try {
        const res = await fetch("/speak", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ text: text, lang: lang })
        });

        const data = await res.json();

        if (!data.success) {
            alert("TTS failed: " + data.error);
            return;
        }

        const audio = new Audio(data.file);
        audio.play();

    } catch(err) {
        console.log("SPEAKER ERROR:", err);
        alert("TTS request error - check console");
    }
}
