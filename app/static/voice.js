// Voice search (Member C). The browser does the listening. Chrome, Edge and Safari can, Firefox can't.

const Listener = window.SpeechRecognition || window.webkitSpeechRecognition;

for (const button of Listener ? document.querySelectorAll("[data-voice]") : []) {
  button.hidden = false;
  const form = button.closest("form");
  const input = form.querySelector("input[name=q]");
  let listener = null; // empty when we are not listening

  button.addEventListener("click", () => {
    if (listener) {
      listener.stop(); // a second click stops it
      return;
    }
    listener = new Listener();
    listener.lang = navigator.language;
    listener.addEventListener("result", (event) => {
      input.value = event.results[0][0].transcript;
      form.submit();
    });
    listener.addEventListener("error", (event) => {
      if (event.error === "not-allowed") input.placeholder = "Allow the microphone to use your voice";
      else if (event.error === "no-speech") input.placeholder = "I heard nothing. Click and try again.";
    });
    listener.addEventListener("end", () => {
      listener = null;
      button.classList.remove("listening");
    });
    button.classList.add("listening");
    listener.start();
  });
}
