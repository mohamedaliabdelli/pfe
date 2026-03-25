//theme managment
function getThemeColors() {
  const styles = getComputedStyle(document.body);

  return {
    text: styles.getPropertyValue('--text').trim(),
    grid: styles.getPropertyValue('--border').trim(),
    surface: styles.getPropertyValue('--surface').trim()
  };
}

function applyTheme(theme) {
  if (theme === "dark") {
    document.body.classList.add("dark");
  } else {
    document.body.classList.remove("dark");
  }

  updateChartsTheme();
}

function toggleTheme() {
  const isDark = document.body.classList.toggle("dark");
  localStorage.setItem("theme", isDark ? "dark" : "light");

  updateChartsTheme();
}

function loadTheme() {
  const saved = localStorage.getItem("theme");

  if (saved) {
    applyTheme(saved);
  } else {
    // Auto détect OS
    const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
    applyTheme(prefersDark ? "dark" : "light");
  }
}

function updateChartsTheme() {
  if (!window.charts) return;

  const colors = getThemeColors();

  Object.values(window.charts).forEach(chart => {
    if (!chart) return;

    // Legend
    if (chart.options.plugins?.legend?.labels) {
      chart.options.plugins.legend.labels.color = colors.text;
    }

    // Tooltip
    if (chart.options.plugins?.tooltip) {
      chart.options.plugins.tooltip.backgroundColor = colors.surface;
      chart.options.plugins.tooltip.titleColor = colors.text;
      chart.options.plugins.tooltip.bodyColor = colors.text;
    }

    // Axes
    if (chart.options.scales) {
      Object.values(chart.options.scales).forEach(scale => {
        if (scale.ticks) scale.ticks.color = colors.text;
        if (scale.grid) scale.grid.color = colors.grid;
      });
    }

    chart.update();
  });
}