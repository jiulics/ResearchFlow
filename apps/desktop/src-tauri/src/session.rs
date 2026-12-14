//! Own one child process and its private pipe for the lifetime of the application.
use std::{
    env,
    io::{self, BufRead, BufReader, Write},
    process::{Child, Command, Stdio},
    sync::mpsc,
    thread,
    time::{Duration, Instant},
};

pub struct Session {
    child: Child,
    pub port: u16,
    secret: String,
}

impl Session {
    pub fn start(temporary: bool) -> io::Result<Self> {
        let service = env::current_exe()?.with_file_name("researchflow-service.exe");
        let mut command = Command::new(service);
        command.arg("--desktop");
        if temporary {
            command.arg("--temporary");
        }
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            const CREATE_NO_WINDOW: u32 = 0x0800_0000;
            command.creation_flags(CREATE_NO_WINDOW);
        }
        let child = command
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .spawn()?;
        let mut session = Self {
            child,
            port: 0,
            secret: String::new(),
        };
        session.initialize()?;
        Ok(session)
    }

    fn initialize(&mut self) -> io::Result<()> {
        let stdout = self.child.stdout.take().expect("configured stdout pipe");
        let (send, receive) = mpsc::sync_channel(1);
        thread::spawn(move || {
            let mut line = String::new();
            let result = BufReader::new(stdout).read_line(&mut line).map(|_| line);
            let _ = send.send(result);
        });
        self.child
            .stdin
            .as_mut()
            .expect("configured stdin pipe")
            .write_all(b"researchflow-v1\n")?;
        let line = receive
            .recv_timeout(Duration::from_secs(90))
            .map_err(|_| io::Error::other("Service startup timed out"))??;
        let (port, secret) = parse_ready(&line)?;
        self.port = port;
        self.secret = secret.to_owned();
        Ok(())
    }

    pub fn script(&self) -> String {
        include_str!("session.js")
            .replace("__PORT__", &self.port.to_string())
            .replace("__TOKEN__", &self.secret)
    }

    pub fn running(&mut self) -> bool {
        matches!(self.child.try_wait(), Ok(None))
    }

    pub fn stop(&mut self) -> bool {
        drop(self.child.stdin.take());
        let deadline = Instant::now() + Duration::from_secs(15);
        while self.running() {
            if Instant::now() >= deadline {
                let _ = self.child.kill();
                let _ = self.child.wait();
                return false;
            }
            thread::sleep(Duration::from_millis(50));
        }
        self.child.wait().is_ok_and(|status| status.success())
    }
}

impl Drop for Session {
    fn drop(&mut self) {
        if self.child.stdin.is_some() {
            self.stop();
        }
    }
}

fn parse_ready(line: &str) -> io::Result<(u16, &str)> {
    let invalid = || io::Error::other("Invalid service handshake");
    let mut parts = line.split_whitespace();
    if parts.next() != Some("READY") {
        return Err(invalid());
    }
    let port = parts
        .next()
        .and_then(|p| p.parse::<u16>().ok())
        .ok_or_else(invalid)?;
    let secret = parts.next().ok_or_else(invalid)?;
    if port == 0
        || parts.next().is_some()
        || secret.len() != 64
        || !secret.bytes().all(|b| b.is_ascii_hexdigit())
    {
        return Err(invalid());
    }
    Ok((port, secret))
}

#[cfg(test)]
mod tests {
    use super::parse_ready;

    #[test]
    fn validates_pipe_response_before_interpolating_script() {
        let secret = "ab".repeat(32);
        let line = format!("READY 8799 {secret}\r\n");
        assert_eq!(parse_ready(&line).unwrap(), (8799, secret.as_str()));
        for bad in [
            "READY 0 ",
            "READY 65536 ",
            "READY 1 !",
            "READY abc ",
            "other 5 ",
        ] {
            assert!(parse_ready(&format!("{bad}{secret}")).is_err());
        }
    }
}
