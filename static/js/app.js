document.querySelectorAll(".stat span").forEach(el => {
  const target = parseInt(el.textContent) || 0;
  let cur = 0;
  const step = Math.max(1, Math.round(target / 40));
  const t = setInterval(() => {
    cur += step;
    if (cur >= target) { cur = target; clearInterval(t); }
    el.textContent = cur;
  }, 20);
});