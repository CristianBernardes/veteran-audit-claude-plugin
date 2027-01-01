//! Audits a project in steps, and keeps the agents that read it inside that project.

pub mod contracts;
pub mod errors;
pub mod git;
pub mod groups;
pub mod inventory;
pub mod languages;
pub mod markdown;
pub mod masking;
pub mod paths;
pub mod programs;
pub mod severity;
pub mod target;
pub mod tools;
pub mod workspace;
