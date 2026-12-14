#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod session;
#[cfg(all(windows, feature = "signed-updates"))]
mod updates;
mod window;
#[cfg(windows)]
use windows_sys::Win32::UI::WindowsAndMessaging::MB_ICONERROR;

fn main() {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    #[cfg(windows)]
    if args.iter().any(|arg| arg == "--check-update") {
        #[cfg(feature = "signed-updates")]
        if updates::run().is_err() {
            message("签名更新未完成，请检查网络及发布文件。", MB_ICONERROR);
            std::process::exit(1);
        }
        #[cfg(not(feature = "signed-updates"))]
        message(
            "此版本不含签名更新。请在「设置 → 版本与更新」中手动检查。",
            0,
        );
        return;
    }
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
        message(
            "无法运行本地工作台。请检查 WebView2 和程序安装是否完整，重启后重试。",
            MB_ICONERROR,
        );
    }
    std::process::exit(code);
}

#[cfg(windows)]
fn message(text: &str, style: u32) -> i32 {
    use windows_sys::Win32::UI::WindowsAndMessaging::MessageBoxW;
    let title: Vec<_> = "ResearchFlow\0".encode_utf16().collect();
    let body: Vec<_> = text.encode_utf16().chain([0]).collect();
    // Both UTF-16 buffers are NUL terminated and live until the dialog closes.
    unsafe { MessageBoxW(std::ptr::null_mut(), body.as_ptr(), title.as_ptr(), style) }
}
