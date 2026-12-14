#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod session;
mod window;

fn main() {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    let smoke = args.iter().any(|arg| arg == "--smoke-test");
    let temporary = args.iter().any(|arg| arg == "--temporary");
    let code = match window::run(smoke, temporary) {
        Ok(code) => code,
        Err(error) => {
            eprintln!("ResearchFlow failed: {error}");
            1
        }
    };
    #[cfg(windows)]
    if !smoke && code != 0 {
        show_failure();
    }
    std::process::exit(code);
}

#[cfg(windows)]
fn show_failure() {
    use windows_sys::Win32::UI::WindowsAndMessaging::{MessageBoxW, MB_ICONERROR};
    let title: Vec<_> = "ResearchFlow\0".encode_utf16().collect();
    let body: Vec<_> = "无法运行本地工作台。请检查 WebView2 和程序安装是否完整，重启后重试。\0"
        .encode_utf16()
        .collect();
    // Both UTF-16 buffers are NUL terminated and live until the dialog closes.
    unsafe {
        MessageBoxW(
            std::ptr::null_mut(),
            body.as_ptr(),
            title.as_ptr(),
            MB_ICONERROR,
        );
    }
}
