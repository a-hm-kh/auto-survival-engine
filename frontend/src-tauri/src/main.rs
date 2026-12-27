#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use tauri::Manager;

struct ApiProcess(Mutex<Option<Child>>);

fn main() {
    tauri::Builder::default()
        .setup(|app| {
            // During development, start the API separately with uvicorn.
            // Packaged builds launch the bundled executable from the resource folder.
            if !cfg!(debug_assertions) {
                let resource_dir = app.path().resource_dir()?;
                let api_path = resource_dir.join("ase-api.exe");
                if !api_path.exists() {
                    return Err(format!("Bundled local API was not found: {}. Build backend/dist/ase-api.exe first.", api_path.display()).into());
                }
                let child = Command::new(&api_path)
                    .stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::null()).spawn()?;
                app.manage(ApiProcess(Mutex::new(Some(child))));
            }
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building Auto Survival Engine")
        .run(|app_handle, event| {
            if let tauri::RunEvent::Exit = event {
                if let Some(state) = app_handle.try_state::<ApiProcess>() {
                    if let Ok(mut guard) = state.0.lock() {
                        if let Some(mut child) = guard.take() {
                            let _ = child.kill();
                            let _ = child.wait();
                        }
                    }
                }
            }
        });
}
