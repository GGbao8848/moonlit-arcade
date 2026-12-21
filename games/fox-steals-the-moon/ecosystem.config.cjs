const path = require("node:path");
module.exports = {apps: [{
  name: "fox-steals-the-moon",
  cwd: __dirname,
  script: path.join(__dirname, ".venv", ...(process.platform === "win32" ? ["Scripts", "python.exe"] : ["bin", "python"])),
  args: ["-u","app.py","--port","8781"],
  interpreter: "none",
  autorestart: true,
  max_restarts: 3
}]};
