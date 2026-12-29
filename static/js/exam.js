document.addEventListener("DOMContentLoaded", () => {
  const shell = document.querySelector("[data-exam-shell]");
  if (!shell) return;

  const form = shell.querySelector("[data-exam-form]");
  const timer = shell.querySelector("[data-timer]");
  const timerBox = shell.querySelector(".timer-box");
  const progressBar = shell.querySelector("[data-progress-bar]");
  const progressText = shell.querySelector("[data-progress-text]");
  const saveStatus = shell.querySelector("[data-save-status]");
  const total = Number(shell.dataset.total || 0);
  const autosaveUrl = shell.dataset.autosaveUrl;
  const csrf = form.querySelector("[name=csrfmiddlewaretoken]").value;
  let remaining = Number(shell.dataset.remaining || 0);
  let submitted = false;

  const answeredCount = () =>
    new Set(
      [...form.querySelectorAll("input[type=radio]:checked")].map(
        (input) => input.dataset.questionId
      )
    ).size;

  const renderProgress = () => {
    const answered = answeredCount();
    progressBar.style.width = total ? `${(answered / total) * 100}%` : "0";
    progressText.textContent = `${answered} از ${total} سؤال پاسخ داده شده`;
  };

  const renderTimer = () => {
    const minutes = Math.floor(remaining / 60);
    const seconds = remaining % 60;
    timer.textContent = `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
    timerBox.classList.toggle("danger", remaining <= 60);
  };

  const submitExam = () => {
    if (submitted) return;
    submitted = true;
    form.submit();
  };

  renderProgress();
  renderTimer();

  const interval = window.setInterval(() => {
    remaining -= 1;
    renderTimer();
    if (remaining <= 0) {
      window.clearInterval(interval);
      saveStatus.textContent = "زمان تمام شد؛ آزمون در حال ثبت خودکار است...";
      submitExam();
    }
  }, 1000);

  form.querySelectorAll("input[type=radio]").forEach((input) => {
    input.addEventListener("change", async () => {
      renderProgress();
      saveStatus.textContent = "در حال ذخیره پاسخ...";
      try {
        const response = await fetch(autosaveUrl, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": csrf,
          },
          body: JSON.stringify({
            question_id: input.dataset.questionId,
            selected_option: input.value,
          }),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "save_failed");
        if (typeof data.remaining_seconds === "number") {
          remaining = data.remaining_seconds;
          renderTimer();
        }
        saveStatus.textContent = "پاسخ ذخیره شد ✓";
      } catch (error) {
        saveStatus.textContent = "ذخیره خودکار انجام نشد؛ اتصال را بررسی کنید. پاسخ هنگام ثبت نهایی هم ارسال می‌شود.";
      }
    });
  });

  form.addEventListener("submit", (event) => {
    if (submitted) return;
    const unanswered = total - answeredCount();
    const message = unanswered
      ? `${unanswered} سؤال بدون پاسخ مانده است. آزمون ثبت نهایی شود؟`
      : "آزمون ثبت نهایی شود؟ بعد از ثبت امکان تغییر پاسخ‌ها نیست.";
    if (remaining > 0 && !window.confirm(message)) {
      event.preventDefault();
      return;
    }
    submitted = true;
  });
});
