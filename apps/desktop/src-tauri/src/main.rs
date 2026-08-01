// ModelSeal Tauri entry point.
// On startup, launches the Python sidecar (modelseal-sidecar.exe) which runs
// the FastAPI server on localhost:8765. The frontend communicates with it via HTTP.

#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .setup(|app| {
            // Launch the Python sidecar process
            let sidecar = app.shell().sidecar("modelseal-sidecar")?;
            let (_child, _mut) = sidecar.spawn()?;
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("error while running ModelSeal");
}
