//! The command line of Veteran Audit. Each step prints JSON for the session.

use std::io;
use std::path::{Path, PathBuf};
use std::process::ExitCode;

use clap::{Args, Parser, Subcommand};
use serde::de::DeserializeOwned;
use serde_json::{Value, json};
use veteran_audit::contracts::Depth;
use veteran_audit::errors::Result;
use veteran_audit::groups::Group;
use veteran_audit::hooks::{collect, guard};
use veteran_audit::steps::{self, Choices};
use veteran_audit::workspace;

/// The steps of an audit, in order. Each one prints JSON for the session.
#[derive(Parser)]
#[command(version)]
struct Cli {
    #[command(subcommand)]
    command: Command,
}

#[derive(Subcommand)]
enum Command {
    #[command(flatten)]
    Step(Step),
    /// Called by Claude Code around the tools of our agents
    #[command(subcommand)]
    Hook(Hook),
}

#[derive(Subcommand)]
enum Step {
    /// Prepare the target and describe it
    Start {
        /// A folder or an https URL
        address: String,
        /// Filled in by Claude Code when it runs our plugin
        #[arg(long, default_value = "")]
        plugin: String,
        /// Use your Git settings and credential
        #[arg(long)]
        use_my_git: bool,
    },
    /// Look for secrets and assign the files
    Plan {
        run: PathBuf,
        #[arg(long, value_enum, default_value = "standard")]
        depth: Depth,
        #[arg(long, value_enum, num_args = 1..)]
        only: Vec<Group>,
        /// Shorter assignments, for a model with little context
        #[arg(long)]
        small: bool,
        /// claude-security covers the security group
        #[arg(long)]
        partner: bool,
    },
    /// Run the slower scanners
    Scan { run: PathBuf },
    /// Validate the answer of an assignment
    Check { run: PathBuf, assignment: String },
    /// Join every source and prepare the verification
    Merge {
        run: PathBuf,
        #[arg(long)]
        partner_results: Option<PathBuf>,
        #[command(flatten)]
        absence: Absence,
    },
    /// Apply the verdicts
    Finish {
        run: PathBuf,
        #[command(flatten)]
        absence: Absence,
    },
    /// Put the report in the project
    Save {
        run: PathBuf,
        /// Needs the person's yes
        #[arg(long)]
        create: bool,
    },
    /// Delete the temporary folder
    Close {
        run: PathBuf,
        /// Close without a saved report
        #[arg(long)]
        discard: bool,
    },
}

#[derive(Args)]
struct Absence {
    /// Go on without the answers that failed twice
    #[arg(long)]
    allow_missing: bool,
}

#[derive(Subcommand)]
enum Hook {
    /// Keep the agents inside the audited project
    Guard,
    /// Save the answers of the agents
    Collect,
}

fn run_step(step: Step) -> Result<Value> {
    let find = |run: PathBuf| workspace::find(Path::new(&run));
    match step {
        Step::Start { address, plugin, use_my_git } => steps::start(&address, &plugin, use_my_git),
        Step::Plan { run, depth, only, small, partner } => {
            steps::make_plan(&find(run)?, Choices { depth, only, small, partner })
        }
        Step::Scan { run } => steps::scan(&find(run)?),
        Step::Check { run, assignment } => steps::check(&find(run)?, &assignment),
        Step::Merge { run, partner_results, absence } => {
            steps::merge(&find(run)?, partner_results, absence.allow_missing)
        }
        Step::Finish { run, absence } => steps::finish(&find(run)?, absence.allow_missing),
        Step::Save { run, create } => steps::save(&find(run)?, create),
        Step::Close { run, discard } => steps::close(&find(run)?, discard),
    }
}

fn read_event<T: DeserializeOwned>() -> serde_json::Result<T> {
    serde_json::from_reader(io::stdin().lock())
}

fn run_hook(hook: &Hook) -> serde_json::Result<Option<Value>> {
    Ok(match hook {
        Hook::Guard => guard::judge(read_event()?),
        Hook::Collect => collect::judge(read_event()?),
    })
}

/// JSON with only ASCII, so that no console can fail on it.
fn print(reply: &Value) {
    let mut line = String::new();
    for letter in reply.to_string().chars() {
        if letter.is_ascii() {
            line.push(letter);
        } else {
            line.extend(letter.encode_utf16(&mut [0; 2]).iter().map(|unit| format!("\\u{unit:04x}")));
        }
    }
    println!("{line}");
}

fn main() -> ExitCode {
    match Cli::parse().command {
        Command::Step(step) => match run_step(step) {
            Ok(reply) => {
                print(&reply);
                ExitCode::SUCCESS
            }
            Err(error) => {
                print(&json!({"error": error.code, "message": error.message}));
                ExitCode::from(2)
            }
        },
        Command::Hook(hook) => match run_hook(&hook) {
            Ok(decision) => {
                decision.iter().for_each(print);
                ExitCode::SUCCESS
            }
            Err(error) => {
                // Not 2, which would block the tool.
                eprintln!("The event of the hook was not understood: {error}.");
                ExitCode::FAILURE
            }
        },
    }
}
