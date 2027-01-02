//! Unprivileged readback of the running kernel. Never apply or repair policy here.
#![forbid(unsafe_code)]

mod support;

use std::fmt::Write;
use std::io::{self, IsTerminal};
use std::path::Path;
use std::process::ExitCode;
use std::{env, fs};

const HELP: &str = "mokernel [status|--version|--quiet|--rust]\n\n  status     what MoOS declares for the kernel, and what the kernel has (default)\n  --version  MoKernel revision and the Linux release it rides\n  --quiet    exit 0 when nothing has drifted; print nothing\n  --rust     show running kernel Rust configuration (0 enabled, 1 disabled, 2 unknown)";

fn read(path: impl AsRef<Path>) -> Option<String> {
    let mut value = fs::read_to_string(path).ok()?;
    value.truncate(value.trim_end_matches('\n').len());
    Some(value)
}

fn membership(found: bool, yes: &str) -> String {
    if found { yes } else { "absent" }.into()
}

struct Kernel<'a> {
    root: &'a Path,
    modules: Option<String>,
    arguments: Option<String>,
}

impl<'a> Kernel<'a> {
    fn snapshot(root: &'a Path) -> Self {
        Self {
            root,
            modules: read(root.join("proc/modules")),
            arguments: read(root.join("proc/cmdline")),
        }
    }

    fn value(&self, kind: &str, name: &str) -> Option<String> {
        match kind {
            "sysctl" => {
                if !name.split('.').all(|part| {
                    !part.is_empty() && part.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'_')
                }) {
                    return None;
                }
                read(self.root.join("proc/sys").join(name.replace('.', "/")))
            }
            "module" => {
                let found = self
                    .modules
                    .as_deref()?
                    .lines()
                    .any(|line| line.split_ascii_whitespace().next() == Some(name));
                Some(membership(found, "loaded"))
            }
            "karg" => {
                let found = self
                    .arguments
                    .as_deref()?
                    .split([' ', '\0'])
                    .any(|s| s == name);
                Some(membership(found, "present"))
            }
            _ => None,
        }
    }
}

#[derive(Default)]
struct Report {
    text: String,
    live: usize,
    drift: usize,
}

fn scheduler_devices(root: &Path) -> Vec<String> {
    let mut disks = Vec::new();
    if let Ok(entries) = fs::read_dir(root.join("sys/block")) {
        for entry in entries.flatten() {
            let Ok(name) = entry.file_name().into_string() else {
                continue;
            };
            if (name.starts_with("nvme") && name.ends_with("n1"))
                || (name.starts_with("sd") && name.len() == 3)
            {
                disks.push(name);
            }
        }
    }
    disks.sort();
    disks
}

fn status(
    root: &Path,
    rev: &str,
    release: &str,
    policy: &str,
    color: bool,
) -> Result<Report, &'static str> {
    let [ok, bad, warn, dim, bold, end] = if color {
        [
            "\x1b[32m", "\x1b[31m", "\x1b[33m", "\x1b[2m", "\x1b[1m", "\x1b[0m",
        ]
    } else {
        [""; 6]
    };
    let mut report = Report::default();
    let out = &mut report.text;
    writeln!(
        out,
        "{bold}MoKernel rev {rev}{end} {dim}on Linux {release}{end}"
    )
    .unwrap();
    writeln!(
        out,
        "{dim}MoOS configures the signed Linux kernel; it does not fork or rebuild it.{end}\n"
    )
    .unwrap();
    let kernel = Kernel::snapshot(root);
    for line in policy.lines().filter(|s| !s.is_empty()) {
        let mut parts = line.split('|');
        let [Some(kind), Some(name), Some(want), Some(why), None] =
            std::array::from_fn(|_| parts.next())
        else {
            return Err("invalid policy row");
        };
        if !matches!(kind, "module" | "sysctl" | "karg") || [name, want, why].contains(&"") {
            return Err("invalid policy field");
        }
        let have = kernel.value(kind, name);
        if have.as_deref() == Some(want) {
            report.live += 1;
            writeln!(out, "  {ok}✓{end} {name:38} {want}").unwrap();
        } else {
            report.drift += 1;
            let v = have.as_deref().filter(|v| !v.is_empty()).unwrap_or("unset");
            writeln!(
                out,
                "  {bad}✗{end} {name:38} {v} (expected {want})\n      {dim}{why}{end}"
            )
            .unwrap();
        }
    }
    if report.live + report.drift == 0 {
        return Err("empty policy");
    }

    writeln!(out, "\n{bold}Per-machine (moos-hardware-adapt){end}").unwrap();
    match read(root.join("etc/moos/hardware-adapt.state")) {
        Some(state) => {
            let first = state.lines().next().unwrap_or_default();
            writeln!(out, "  {dim}·{end} adapted: {first:.72}").unwrap();
        }
        None => writeln!(out, "  {warn}!{end} this machine has not been adapted yet").unwrap(),
    }
    let freq = root.join("sys/devices/system/cpu/cpu0/cpufreq");
    let khz = |file: &str| read(freq.join(file))?.parse::<u64>().ok();
    if let (Some(cap), Some(max)) = (
        khz("scaling_max_freq"),
        khz("cpuinfo_max_freq").filter(|v| *v > 0),
    ) {
        let percent = u128::from(cap) * 100 / u128::from(max);
        if percent < 95 {
            writeln!(
                out,
                "  {bad}✗{end} CPU ceiling {} MHz of {} MHz ({percent}%)",
                cap / 1000,
                max / 1000
            )
            .unwrap();
            report.drift += 1;
        } else {
            writeln!(out, "  {ok}✓{end} CPU may use its full {} MHz", max / 1000).unwrap();
            report.live += 1;
        }
    }
    for disk in scheduler_devices(root) {
        if let Some(raw) = read(root.join("sys/block").join(&disk).join("queue/scheduler")) {
            let active = raw
                .split_ascii_whitespace()
                .find_map(|s| s.strip_prefix('[')?.strip_suffix(']'))
                .unwrap_or("");
            writeln!(out, "  {dim}·{end} {disk:12} I/O scheduler {active}").unwrap();
        }
    }
    if report.drift == 0 {
        writeln!(
            out,
            "\n{ok}✓ {} kernel settings live, 0 drifted{end}",
            report.live
        )
        .unwrap();
    } else {
        writeln!(
            out,
            "\n{bad}✗ {} drifted{end}, {} live",
            report.drift, report.live
        )
        .unwrap();
        writeln!(
            out,
            "{dim}A drifted value means the kernel is NOT running what MoOS declared.{end}"
        )
        .unwrap();
    }
    Ok(report)
}

fn main() -> ExitCode {
    let mut args = env::args().skip(1);
    let (Some(rev), Some(policy)) = (args.next(), args.next()) else {
        return ExitCode::from(2);
    };
    let arg = args.next().unwrap_or_default();
    let release = read("/proc/sys/kernel/osrelease").unwrap_or_else(|| "unknown".into());
    match arg.as_str() {
        "--rust" => return support::report(&release),
        "--help" | "-h" => println!("{HELP}"),
        "--version" | "version" => println!("MoKernel rev {rev} on Linux {release}"),
        "" | "status" | "-q" | "--quiet" => {
            match status(
                Path::new("/"),
                &rev,
                &release,
                &policy,
                io::stdout().is_terminal(),
            ) {
                Ok(report) => {
                    if !arg.starts_with('-') {
                        print!("{}", report.text);
                    }
                    if report.drift > 0 {
                        return ExitCode::FAILURE;
                    }
                }
                Err(reason) => {
                    eprintln!("mokernel: {reason}");
                    return ExitCode::from(2);
                }
            }
        }
        _ => {
            eprintln!("mokernel: unknown argument '{arg}' (try --help)");
            return ExitCode::from(2);
        }
    }
    ExitCode::SUCCESS
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::path::PathBuf;
    use std::sync::atomic::{AtomicU32, Ordering};

    struct Fixture(PathBuf);

    impl Fixture {
        fn new() -> Self {
            static NEXT: AtomicU32 = AtomicU32::new(0);
            let dir = env::temp_dir().join(format!(
                "mokernel-{}-{}",
                std::process::id(),
                NEXT.fetch_add(1, Ordering::Relaxed)
            ));
            fs::create_dir(&dir).unwrap();
            Self(dir)
        }
        fn put(&self, path: &str, data: &str) {
            let path = self.0.join(path);
            fs::create_dir_all(path.parent().unwrap()).unwrap();
            fs::write(path, data).unwrap();
        }
        fn check(&self, policy: &str) -> Report {
            status(&self.0, "2", "test", policy, false).unwrap()
        }
    }

    impl Drop for Fixture {
        fn drop(&mut self) {
            fs::remove_dir_all(&self.0).unwrap();
        }
    }

    const COMMON: &str = "sysctl|vm.swappiness|150|zram\nmodule|tcp_bbr|loaded|pacing";
    const ARG: &str = "karg|preempt=full|present|latency";

    #[test]
    fn exact_names_and_scoped_arguments() {
        let f = Fixture::new();
        f.put("proc/sys/vm/swappiness", "150\n");
        f.put("proc/modules", "tcp_bbr_extra 1 0\nother 1 tcp_bbr\n");
        f.put("proc/cmdline", "nopreempt=full preempt=fuller\n");
        assert_eq!(f.check(COMMON).drift, 1);
        assert_eq!(f.check(ARG).drift, 1);
        f.put("proc/modules", "tcp_bbr 1 0\n");
        f.put("proc/cmdline", "quiet\0preempt=full\n");
        assert_eq!(f.check(COMMON).live, 2);
        assert_eq!(f.check(&format!("{COMMON}\n{ARG}")).live, 3);
    }

    #[test]
    fn missing_evidence_never_passes() {
        let f = Fixture::new();
        let r = f.check(COMMON);
        assert_eq!((r.live, r.drift), (0, 2));
        assert!(r.text.contains("unset (expected 150)"));
        assert!(r.text.contains("not been adapted yet"));
        assert!(
            Kernel::snapshot(&f.0)
                .value("sysctl", "../cmdline")
                .is_none()
        );
        for malformed in ["", "\n", "sysctl|||", "unknown|x|y|z", "sysctl|x|y|z|oops"] {
            assert!(status(&f.0, "2", "test", malformed, false).is_err());
        }
    }

    #[test]
    fn cpu_boundary_scheduler_and_state() {
        let f = Fixture::new();
        f.put("proc/cmdline", "preempt=full");
        f.put(
            "sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq",
            "2000000",
        );
        let cap = "sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq";
        f.put(cap, "1899999");
        f.put("sys/block/sda/queue/scheduler", "none [bfq] kyber\n");
        f.put("sys/block/sda1/queue/scheduler", "[wrong]");
        f.put("etc/moos/hardware-adapt.state", "first\nprivate");
        let r = f.check(ARG);
        assert_eq!(r.drift, 1);
        assert!(r.text.contains("(94%)") && r.text.contains("scheduler bfq"));
        assert!(r.text.contains("adapted: first"));
        assert!(!r.text.contains("private") && !r.text.contains("wrong"));
        f.put(cap, "1900000");
        assert_eq!(f.check(ARG).live, 2);
    }
}
