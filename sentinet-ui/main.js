const { app, BrowserWindow, Tray, Menu, nativeImage } = require("electron")
const { spawn } = require("child_process")
const path = require("path")

let mainWindow = null
let launchWindow = null
let apiProcess = null

// ── Launch the Python API ──────────────────────────────────────────
function startAPI() {
  const pythonPath = "python"
  const apiScript  = path.join(__dirname, "..", "sentinet_api.py")

  apiProcess = spawn(pythonPath, [apiScript], {
    cwd: path.join(__dirname, ".."),
    detached: false,
    shell: true
  })

  apiProcess.stdout.on("data", (data) => {
    console.log("[API]", data.toString())
  })
  apiProcess.stderr.on("data", (data) => {
    console.error("[API ERR]", data.toString())
  })
  apiProcess.on("close", (code) => {
    console.log("[API] exited with code", code)
  })
}

// ── Kill the Python API on exit ────────────────────────────────────
function stopAPI() {
  if (apiProcess) {
    // Windows needs taskkill to kill child processes
    spawn("taskkill", ["/pid", apiProcess.pid, "/f", "/t"])
    apiProcess = null
  }
}

// ── Create the launcher / splash window ───────────────────────────
function createLauncher() {
  launchWindow = new BrowserWindow({
    width: 500,
    height: 600,
    resizable: false,
    frame: false,
    transparent: false,
    title: "Sentinet",
    webPreferences: {
      nodeIntegration: true,
      contextIsolation: false
    }
  })
  launchWindow.loadFile("launcher.html")
}

// ── Create the main dashboard window ──────────────────────────────
function createMain() {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 820,
    title: "Sentinet - Privacy Shield",
    show: false,
    webPreferences: {
      nodeIntegration: true,
      contextIsolation: false,
      webviewTag: true
    }
  })
  mainWindow.loadFile("index.html")
  mainWindow.once("ready-to-show", () => {
    mainWindow.show()
    if (launchWindow) {
      launchWindow.close()
      launchWindow = null
    }
  })
  mainWindow.on("closed", () => {
    mainWindow = null
    stopAPI()
    app.quit()
  })
}

// ── IPC from launcher — user clicked START ─────────────────────────
const { ipcMain } = require("electron")

ipcMain.on("start-sentinet", () => {
  startAPI()
  // Wait 2.5s for API to boot then open dashboard
  setTimeout(() => {
    createMain()
  }, 2500)
})

ipcMain.on("quit-app", () => {
  stopAPI()
  app.quit()
})

// ── App ready ──────────────────────────────────────────────────────
app.whenReady().then(() => {
  createLauncher()
})

app.on("window-all-closed", () => {
  stopAPI()
  if (process.platform !== "darwin") app.quit()
})

app.on("before-quit", () => {
  stopAPI()
})