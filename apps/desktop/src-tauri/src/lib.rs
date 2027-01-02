use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use tauri::Manager;

struct SidecarState(Mutex<Option<Child>>);

/// Spawns the local Python FastAPI + WebSocket engine bridge (engine/run_bridge.py)
/// bound exclusively to 127.0.0.1:8765.
fn spawn_python_bridge() -> Option<Child> {
    let candidates = ["python", "python3", "py"];
    for bin in candidates {
        if let Ok(child) = Command::new(bin)
            .arg("../../engine/run_bridge.py")
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
        {
            return Some(child);
        }
    }
    None
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .manage(SidecarState(Mutex::new(None)))
        .setup(|app| {
            if let Some(child) = spawn_python_bridge() {
                let state = app.state::<SidecarState>();
                if let Ok(mut guard) = state.0.lock() {
                    *guard = Some(child);
                }
            }
            Ok(())
        })
        .on_window_event(|window, event| {
            if matches!(event, tauri::WindowEvent::Destroyed) {
                let state = window.state::<SidecarState>();
                if let Ok(mut guard) = state.0.lock() {
                    if let Some(mut child) = guard.take() {
                        let _ = child.kill();
                    }
                }
            }
        })
        .run(tauri::generate_context!())
        .expect("error while running MIDCRUSH-JARVIS 5.0");
}
