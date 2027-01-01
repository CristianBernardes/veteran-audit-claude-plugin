//! Finds and runs other programs, never one from inside the audited project.

use std::env;
use std::ffi::OsStr;
use std::io;
use std::os::unix::fs::PermissionsExt;
use std::os::unix::process::CommandExt;
use std::path::{Path, PathBuf};
use std::process::{Command, Output, Stdio};
use std::sync::mpsc::{self, Receiver, RecvTimeoutError};
use std::thread;
use std::time::Duration;

use rustix::process::{Pid, Signal, kill_process_group};

/// How long a program that was stopped may take to disappear.
const TIME_TO_STOP: Duration = Duration::from_secs(5);

/// The full path of a program, or None when it is not installed.
pub fn find_program(name: &str) -> Option<PathBuf> {
    find_program_in(&env::var_os("PATH")?, name)
}

/// Only the absolute folders count. A relative one may be the audited project, which could hold its own `git`.
pub fn find_program_in(folders: &OsStr, name: &str) -> Option<PathBuf> {
    env::split_paths(folders)
        .filter(|folder| folder.is_absolute())
        .map(|folder| folder.join(name))
        .find(|path| is_executable(path))
}

fn is_executable(path: &Path) -> bool {
    path.metadata().is_ok_and(|details| details.is_file() && details.permissions().mode() & 0o111 != 0)
}

/// A program in progress. It is stopped, with every program that it started, when nobody waits for it any more.
pub struct Running {
    group: Option<Pid>,
    finished: Receiver<io::Result<Output>>,
    is_over: bool,
}

impl Running {
    /// Start the program in a group of its own, without anything to read from.
    pub fn start(command: &mut Command) -> io::Result<Self> {
        let child = command.stdin(Stdio::null()).process_group(0).spawn()?;
        let group = i32::try_from(child.id()).ok().and_then(Pid::from_raw);
        let (sender, finished) = mpsc::channel();
        thread::spawn(move || sender.send(child.wait_with_output()));
        Ok(Self { group, finished, is_over: false })
    }

    /// What the program left, or None if it is still working after `limit`.
    pub fn wait(&mut self, limit: Duration) -> io::Result<Option<Output>> {
        match self.finished.recv_timeout(limit) {
            Ok(result) => {
                self.is_over = true;
                result.map(Some)
            }
            Err(RecvTimeoutError::Timeout) => Ok(None),
            Err(RecvTimeoutError::Disconnected) => Err(io::Error::other("the program could not be followed")),
        }
    }
}

impl Drop for Running {
    fn drop(&mut self) {
        if let (false, Some(group)) = (self.is_over, self.group) {
            // The only failure possible is that the group has just ended by itself.
            if kill_process_group(group, Signal::KILL).is_ok() {
                let _ = self.finished.recv_timeout(TIME_TO_STOP);
            }
        }
    }
}

/// Run a program to its end and keep what it printed. None means that it took too long and was stopped.
pub fn run(command: &mut Command, limit: Duration) -> io::Result<Option<Output>> {
    Running::start(command.stdout(Stdio::piped()).stderr(Stdio::piped()))?.wait(limit)
}
