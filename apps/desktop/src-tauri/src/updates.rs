//! A separate, explicit invocation keeps the workbench and its database closed during installation.
use std::{error::Error, time::Duration};
use tauri::async_runtime::block_on;
use tauri_plugin_updater::UpdaterExt;
use windows_sys::Win32::UI::WindowsAndMessaging::{
    IDYES, MB_DEFBUTTON2, MB_ICONINFORMATION, MB_ICONQUESTION, MB_YESNO,
};

use crate::message;

fn allowed(version: &str, url: &str) -> bool {
    let parts: Vec<_> = version.split('.').collect();
    parts.len() == 3
        && parts.iter().all(|part| !part.is_empty() && part.bytes().all(|b| b.is_ascii_digit()))
        && url == format!("https://github.com/jiulics/ResearchFlow/releases/download/v{version}/ResearchFlow_{version}_x64-setup.exe")
}

pub fn run() -> Result<(), Box<dyn Error>> {
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_updater::Builder::new().build())
        .build(tauri::generate_context!())?;
    let updater = app
        .updater_builder()
        .timeout(Duration::from_secs(300))
        .restart_after_install(false)
        .build()?;
    let Some(update) = block_on(updater.check())? else {
        message("尚无新的签名版本。", MB_ICONINFORMATION);
        return Ok(());
    };
    if !allowed(&update.version, update.download_url.as_str()) {
        return Err("Unexpected update target".into());
    }
    let prompt = format!(
        "发现研流 v{}。请确认已保存资料并关闭工作台。现在下载、验证签名并安装吗？",
        update.version
    );
    if message(&prompt, MB_YESNO | MB_ICONQUESTION | MB_DEFBUTTON2) == IDYES {
        block_on(update.download_and_install(|_, _| {}, || {}))?;
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::allowed;

    #[test]
    fn only_accepts_the_matching_github_release_asset() {
        let url = "https://github.com/jiulics/ResearchFlow/releases/download/v1.2.3/ResearchFlow_1.2.3_x64-setup.exe";
        assert!(allowed("1.2.3", url));
        assert!(!allowed("1.2.4", url));
        assert!(!allowed("1.2.3", &url.replace("github.com", "example.org")));
        assert!(!allowed("1.2.3", &url.replace("https:", "http:")));
    }
}
