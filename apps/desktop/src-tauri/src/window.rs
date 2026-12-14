use crate::session::Session;
use std::{
    error::Error,
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc, Mutex,
    },
    thread,
    time::{Duration, Instant},
};
use tauri::{webview::NewWindowResponse, Url, WebviewUrl, WebviewWindowBuilder};

fn allowed(url: &Url, port: u16) -> bool {
    url.scheme() == "http"
        && url.host_str() == Some("127.0.0.1")
        && url.port() == Some(port)
        && url.username().is_empty()
        && url.password().is_none()
        && url.path() == "/"
}

pub fn run(smoke: bool, temporary: bool) -> Result<i32, Box<dyn Error>> {
    let service = Session::start(temporary || smoke)?;
    let port = service.port;
    let script = service.script();
    let url = Url::parse(&format!("http://127.0.0.1:{port}/#/experiments"))?;
    let passed = Arc::new(AtomicBool::new(false));
    let signal = passed.clone();

    let app = tauri::Builder::default()
        .setup(move |app| {
            let window = WebviewWindowBuilder::new(app, "main", WebviewUrl::External(url))
                .title("研流 · ResearchFlow")
                .inner_size(1350.0, 900.0)
                .min_inner_size(880.0, 620.0)
                .center()
                .visible(!smoke)
                .incognito(true)
                .initialization_script(script)
                .on_navigation(move |url| allowed(url, port))
                .on_new_window(|_, _| NewWindowResponse::Deny);

            if smoke {
                window
                    .initialization_script(include_str!("smoke.js"))
                    .on_document_title_changed(move |_, title| {
                        if title == "ResearchFlow smoke passed" {
                            signal.store(true, Ordering::Release);
                        }
                    })
                    .build()?;
            } else {
                window.build()?;
            }
            Ok(())
        })
        .build(tauri::generate_context!())?;

    let session = Arc::new(Mutex::new(service));
    let monitor = session.clone();
    let handle = app.handle().clone();
    let done = Arc::new(AtomicBool::new(false));
    let stop = done.clone();
    let check = passed.clone();
    let watcher = thread::spawn(move || {
        let deadline = Instant::now() + Duration::from_secs(60);
        while !stop.load(Ordering::Acquire) {
            if !monitor.lock().is_ok_and(|mut s| s.running()) {
                handle.exit(1);
                break;
            }
            if smoke && (check.load(Ordering::Acquire) || Instant::now() >= deadline) {
                handle.exit(if check.load(Ordering::Acquire) { 0 } else { 1 });
                break;
            }
            thread::sleep(Duration::from_millis(200));
        }
    });
    let code = app.run_return(|_, _| {});
    done.store(true, Ordering::Release);
    let _ = watcher.join();
    let clean = session.lock().is_ok_and(|mut s| s.stop());
    if !clean || (smoke && !passed.load(Ordering::Acquire)) {
        return Ok(1);
    }
    Ok(code)
}

#[cfg(test)]
mod tests {
    use super::allowed;
    use tauri::Url;

    #[test]
    fn only_this_workbench_can_navigate() {
        let parse = |s: &str| Url::parse(s).unwrap();
        assert!(allowed(&parse("http://127.0.0.1:7000/#/library"), 7000));
        for other in [
            "http://127.0.0.1:7001/",
            "http://localhost:7000/",
            "http://127.0.0.1:7000/api/runs",
            "https://example.org/",
        ] {
            assert!(!allowed(&parse(other), 7000));
        }
    }
}
