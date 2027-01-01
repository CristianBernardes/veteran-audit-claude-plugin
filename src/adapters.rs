//! What changes from one coding agent to another. The rest of the audit never asks which one it is.

use std::env;
use std::fs;
use std::path::{Path, PathBuf};

use crate::contracts::{Adapter, State, name_of};
use crate::errors::{AuditError, Result};
use crate::groups::Level;
use crate::workspace::{self, STATE};

/// The page of our skill, which marks the folder that holds the instructions and the settings.
const SKILL_PAGE: &str = "SKILL.md";
const SKILL_IN_THE_REPOSITORY: &str = "skills/audit";

impl Adapter {
    /// The adapter to use, decided by evidence, because a model may only guess which agent it is.
    ///
    /// Claude Code replaces `${CLAUDE_PLUGIN_ROOT}` in our page with a real folder. For any other agent,
    /// the shell turns it into an empty text.
    pub fn detect(plugin: &str) -> Self {
        let has_our_hooks = !plugin.is_empty() && Path::new(plugin).join("hooks/hooks.json").is_file();
        if has_our_hooks { Self::ClaudeCode } else { Self::Any }
    }

    pub fn in_use(run: &Path) -> Result<Self> {
        Ok(workspace::read_json::<State>(&run.join(STATE))?.adapter)
    }

    /// Whether hooks save the answers and refuse any reading outside the project.
    pub fn has_hooks(self) -> bool {
        self == Self::ClaudeCode
    }

    /// The model for a level, when this agent knows the names of our models.
    pub fn model(self, level: Level) -> Option<&'static str> {
        self.has_hooks().then_some(match level {
            Level::Light => "haiku",
            Level::Medium => "sonnet",
            Level::Strongest => "fable",
        })
    }

    /// How this agent asks, starts auditors and receives their answers.
    pub fn guide(self) -> Result<String> {
        read_page("adapters", &name_of(&self))
    }
}

/// The folder of our skill, which holds this program.
pub fn skill_folder() -> Result<PathBuf> {
    let missing = || AuditError::new("broken_installation", "The files of the skill were not found. Install it again.");
    let program = env::current_exe().map_err(|_| missing())?;
    let candidates =
        program.ancestors().flat_map(|folder| [folder.to_path_buf(), folder.join(SKILL_IN_THE_REPOSITORY)]);
    candidates.into_iter().find(|folder| folder.join(SKILL_PAGE).is_file()).ok_or_else(missing)
}

/// One of the Markdown pages of our skill.
pub fn read_page(folder: &str, name: &str) -> Result<String> {
    let path = skill_folder()?.join(folder).join(format!("{name}.md"));
    fs::read_to_string(&path).map_err(AuditError::on(&path))
}
