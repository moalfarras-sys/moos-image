//! Kconfig describes the build that produced this release. It cannot certify
//! module signatures, toolchain compatibility, or whether a driver is bound.
use super::read;
use std::path::Path;
use std::process::ExitCode;

#[derive(Debug, PartialEq)]
enum Flag {
    Enabled,
    Disabled,
    Unknown,
}

fn flag(config: &str, key: &str) -> Flag {
    let enabled = format!("{key}=y");
    let disabled = format!("# {key} is not set");
    let assignment = format!("{key}=");
    let mut matches = config
        .lines()
        .filter(|s| s.starts_with(&assignment) || *s == disabled);
    match (matches.next(), matches.next()) {
        (Some(s), None) if s == enabled => Flag::Enabled,
        (Some(s), None) if s == disabled => Flag::Disabled,
        _ => Flag::Unknown,
    }
}

pub fn report(release: &str) -> ExitCode {
    if release.is_empty() || matches!(release, "." | ".." | "unknown") || release.contains('/') {
        eprintln!("mokernel: missing Linux release");
        return ExitCode::from(2);
    }
    let modules = Path::new("/usr/lib/modules").join(release);
    let Some(config) = read(modules.join("config")) else {
        eprintln!("mokernel: unavailable kernel configuration for {release}");
        return ExitCode::from(2);
    };
    let arch = flag(&config, "CONFIG_HAVE_RUST");
    let rust = flag(&config, "CONFIG_RUST");
    println!("Linux {release} ({})", std::env::consts::ARCH);
    println!("CONFIG_HAVE_RUST: {arch:?}\nCONFIG_RUST: {rust:?}");
    println!(
        "Rust build directory: {}",
        if modules.join("build/rust").is_dir() {
            "present"
        } else {
            "unavailable"
        }
    );
    println!("Module build and signing compatibility: unverified");
    match (arch, rust) {
        (Flag::Enabled, Flag::Enabled) => ExitCode::SUCCESS,
        (_, Flag::Disabled) | (Flag::Disabled, Flag::Unknown) => ExitCode::FAILURE,
        _ => ExitCode::from(2),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn only_exact_unambiguous_flags_count() {
        let key = "CONFIG_RUST";
        assert_eq!(
            flag("CONFIG_RUST=y\nCONFIG_RUSTC_VERSION=1", key),
            Flag::Enabled
        );
        assert_eq!(flag("# CONFIG_RUST is not set", key), Flag::Disabled);
        for bad in [
            "",
            "CONFIG_RUST_IS_AVAILABLE=y",
            "CONFIG_RUST=m",
            "CONFIG_RUST=y\n# CONFIG_RUST is not set",
        ] {
            assert_eq!(flag(bad, key), Flag::Unknown);
        }
    }
}
