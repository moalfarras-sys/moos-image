#!/usr/bin/env bash
# One command per release batch (RELEASE.md, "دفعات الإصدار").
#
# Builds the signed candidate from one fixed revision, runs every boot proof in parallel on the
# exact digests the build signed, waits for all of them, and prints the promotion command — or, with
# --promote, dispatches it after re-checking that main still carries the candidate's exact tree.
#
# It never re-runs a job (promotion accepts run_attempt 1 only) and never moves a tag itself.
#
#   scripts/release-candidate.sh                 # build + proofs from main, print promotion
#   scripts/release-candidate.sh --promote       # ... and promote when every x86 proof passed
#   scripts/release-candidate.sh --full --promote  # include NVIDIA and Cloud
#   scripts/release-candidate.sh --ref BRANCH    # prove a branch without promoting (no --promote)
#   scripts/release-candidate.sh --expected-revision SHA --promote  # pin reviewed source
set -euo pipefail

ref="main"
scope=desktop
promote=0
expected_revision=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        --ref) ref="${2:?--ref needs a branch}"; shift 2 ;;
        --full) scope=full; shift ;;
        --promote) promote=1; shift ;;
        --expected-revision) expected_revision="${2:?--expected-revision needs a full commit SHA}"; shift 2 ;;
        -h|--help) sed -n '2,15p' "$0"; exit 0 ;;
        *) echo "release-candidate: unknown argument: $1" >&2; exit 2 ;;
    esac
done
if [ -n "$expected_revision" ] && ! [[ "$expected_revision" =~ ^[0-9a-f]{40}$ ]]; then
    echo "release-candidate: --expected-revision must be a full lowercase commit SHA" >&2
    exit 2
fi
if [ "$promote" -eq 1 ] && [ "$ref" != "main" ]; then
    echo "release-candidate: --promote is only valid for main" >&2
    exit 2
fi
for tool in gh git timeout; do
    command -v "$tool" >/dev/null || { echo "release-candidate: $tool is required" >&2; exit 2; }
done

git fetch -q origin "$ref"
revision="$(git rev-parse "origin/$ref")"
if [ -n "$expected_revision" ] && [ "$revision" != "$expected_revision" ]; then
    echo "release-candidate: $ref moved from reviewed $expected_revision to $revision; refusing dispatch" >&2
    exit 1
fi
echo "candidate revision: $revision ($ref), x86 scope: $scope"
work="$(mktemp -d "${TMPDIR:-/var/tmp}/moos-release-candidate.XXXXXX")"
trap 'rm -rf -- "$work"' EXIT

# Metadata reads may fail after a workflow was already dispatched. Retry only
# these read commands, with a finite per-attempt deadline. A failed listing is
# never evidence that no build exists; callers must fail closed rather than
# dispatching another candidate. Mutation commands stay outside this helper.
gh_read() {
    local dispatched_id=""
    # Only dispatch() supplies this context, after its single successful POST.
    # A newly returned run can briefly be absent from the run-view endpoint.
    # Ordinary reads/listings must still treat 404 as a permanent refusal.
    if [ "${1:-}" = --dispatched-run ]; then
        if ! [[ "${2:-}" =~ ^[0-9]+$ ]] || [ "${3:-}:${4:-}" != run:view ] \
            || [ "${5:-}" != "${2:-}" ]; then
            echo "release-candidate: refusing mismatched dispatched-run read" >&2
            return 2
        fi
        dispatched_id="$2"; shift 2
    fi
    case "${1:-}:${2:-}" in
        run:view|run:list) ;;
        *) echo "release-candidate: refusing non-metadata retry" >&2; return 2 ;;
    esac
    local read_dir attempt retryable status=1 delay=2
    read_dir="$(mktemp -d "$work/read.XXXXXX")" || return 1
    for attempt in 1 2 3; do
        if timeout --kill-after=5s 30s gh "$@" > "$read_dir/out" 2> "$read_dir/err"; then
            cat "$read_dir/err" >&2
            cat "$read_dir/out"
            rm -rf -- "$read_dir"
            return 0
        else
            status=$?
        fi
        cat "$read_dir/err" >&2
        retryable=0
        if [ "$status" -eq 124 ] || [ "$status" -eq 137 ] ||
            grep -Eiq 'HTTP (408|429|5[0-9]{2})|TLS handshake timeout|i/o timeout|connection (reset|refused)|unexpected EOF|temporary failure|no such host|network is unreachable' "$read_dir/err"; then
            retryable=1
        elif [ -n "$dispatched_id" ] && grep -Eiq 'HTTP 404([^0-9]|$)' "$read_dir/err"; then
            retryable=1
        fi
        if [ "$attempt" -eq 3 ] || [ "$retryable" -eq 0 ]; then
            break
        fi
        echo "release-candidate: metadata read failed; retry $((attempt + 1))/3 in ${delay}s" >&2
        sleep "$delay"
        delay=$((delay * 2))
    done
    rm -rf -- "$read_dir"
    return "$status"
}

dispatch() {
    local workflow="$1"; shift
    local output url id head_sha
    output="$(gh workflow run "$workflow" --ref "$ref" "$@" 2>&1)" || {
        echo "release-candidate: dispatch of $workflow failed: $output" >&2
        return 1
    }
    url="$(grep -Eo 'https://github\.com/[^ ]+/actions/runs/[0-9]+' <<<"$output" | tail -n1)"
    [ -n "$url" ] || { echo "release-candidate: $workflow returned no run URL: $output" >&2; return 1; }
    id="${url##*/}"
    # Keep the already-created run visible even if its subsequent GET fails.
    echo "release-candidate: dispatched $workflow run $id: $url" >&2
    if ! head_sha="$(gh_read --dispatched-run "$id" run view "$id" --json headSha --jq .headSha)" \
        || [ -z "$head_sha" ] || [ "$head_sha" = null ]; then
        echo "release-candidate: metadata for created run $id of $workflow is unreadable; refusing redispatch" >&2
        return 1
    fi
    # A run for another revision would make every later proof meaningless.
    [ "$head_sha" = "$revision" ] || {
        echo "release-candidate: run $id of $workflow is not on $revision" >&2
        return 1
    }
    echo "$id"
}

# wait_run <run id> <label> [adopt]
#   adopt: only the signed BUILD may inherit a superseding run, when revision
#   and selected editions both match. A disk/ISO proof is dispatched with an explicit image
#   reference, so another run on the same commit is not necessarily the same
#   proof and is never adopted.
wait_run() {
    local id="$1" label="$2" adopt="${3:-}" state="" try
    local minutes="${MOOS_RELEASE_WAIT_MINUTES:-720}"
    case "$minutes" in ''|*[!0-9]*) minutes=720 ;; esac
    [ "$minutes" -ge 1 ] && [ "$minutes" -le 1440 ] || minutes=720
    gh run watch "$id" --exit-status --interval 60 >/dev/null 2>&1 || true
    # `gh run watch` also exits non-zero when the API is unreachable. The
    # 2026-09-17 W2 release printed FAIL for two QCOW2 proofs that had in fact
    # succeeded, only because the host lost api.github.com while watching. The
    # verdict is therefore the run's own recorded status, re-read until the API
    # answers and the run is complete — never the watcher's exit code.
    #
    # The re-read must outlast the run, not a guess at it. It was 120 minutes:
    # on 2026-11-25 the watcher returned early, the dispatched build of 2964e832
    # sat queued for 2 h 55 min behind the push build of the same revision
    # (build.yml queues, it never cancels), and the cycle printed
    # "FAIL signed x86 build (state: in_progress 1)" for a build that was still
    # running. A readable queued/in_progress state is not a failure; the bound
    # (12 h) covers a queued build plus its own, and stays finite.
    for try in $(seq 1 "$minutes"); do
        state="$(gh_read run view "$id" --json status,conclusion,attempt \
            --jq '.status + " " + (.conclusion // "") + " " + (.attempt|tostring)' 2>/dev/null)" || state=""
        case "$state" in
            "completed "*) break ;;
        esac
        sleep 60
    done
    if [ "$state" = "completed success 1" ]; then
        echo "PASS $label (run $id)"
        return 0
    fi
    # A cancelled dispatch can adopt only a successful first attempt
    # for the same scope on this branch and revision. Never adopt a nightly.
    if [ "$adopt" = adopt ] && [ "${state#completed }" = "cancelled 1" ]; then
        local workflow="" replacement=""
        workflow="$(gh_read run view "$id" --json workflowName --jq .workflowName 2>/dev/null)" || workflow=""
        if [ -n "$workflow" ]; then
            # Same rule as the reuse above: a superseding run that promotion will refuse
            # is not a replacement. If the nightly cancelled our dispatch and only the
            # nightly finished, this finds nothing and the cycle fails here — which is
            # an hour of proofs saved, and the fix is to run the cycle again.
            replacement="$(gh_read run list --workflow "$workflow" --branch "$ref" --json databaseId,displayTitle,headSha,status,conclusion,attempt,event \
                --jq "[.[] | select(.headSha == \"$revision\" and .status == \"completed\"
                       and .conclusion == \"success\" and .attempt == 1
                       and .event == \"workflow_dispatch\" and .displayTitle == \"MoOS x86 $scope\")][0].databaseId" 2>/dev/null)" || replacement=""
        fi
        if [ -n "$replacement" ] && [ "$replacement" != "null" ] && [ "$replacement" != "$id" ]; then
            echo "PASS $label (run $id was superseded on $revision; run $replacement proved it)"
            printf '%s' "$replacement" > "$work/$label.adopted"
            return 0
        fi
    fi
    echo "FAIL $label (run $id, state: ${state:-unreadable})"
    return 1
}

# Restrict all three selection paths to the requested build scope and ref.
# A full release cannot inherit a desktop-only run. The downloaded manifests
# independently bind the scope, signed digest and revision before any proof.
build_id="$(gh_read run list --workflow build.yml --branch "$ref" --json databaseId,displayTitle,headSha,status,conclusion,attempt,event \
    --jq "[.[] | select(.headSha == \"$revision\" and .status == \"completed\"
           and .conclusion == \"success\" and .attempt == 1
           and .event == \"workflow_dispatch\" and .displayTitle == \"MoOS x86 $scope\")][0].databaseId")" || {
    echo "release-candidate: signed build listing is unreadable; refusing duplicate dispatch" >&2
    exit 1
}
if [ -n "$build_id" ] && [ "$build_id" != "null" ]; then
    echo "signed build: reusing run $build_id (already built $revision)"
else
    # A dispatched first attempt of this revision may still be queued or running —
    # for instance after an earlier cycle stopped waiting for it. Wait on that run;
    # a second dispatch would only queue a duplicate build of the same commit.
    active_id="$(gh_read run list --workflow build.yml --branch "$ref" --json databaseId,displayTitle,headSha,status,attempt,event \
        --jq "[.[] | select(.headSha == \"$revision\" and .status != \"completed\"
               and .attempt == 1 and .event == \"workflow_dispatch\" and .displayTitle == \"MoOS x86 $scope\")][0].databaseId")" || {
        echo "release-candidate: active signed build listing is unreadable; refusing duplicate dispatch" >&2
        exit 1
    }
    if [ -n "$active_id" ] && [ "$active_id" != "null" ]; then
        build_id="$active_id"
        echo "signed build: waiting on existing run $build_id ($revision)"
    else
        build_id="$(dispatch build.yml -f "scope=$scope")"
        echo "signed build: run $build_id"
    fi
    wait_run "$build_id" "signed x86 build" adopt || exit 1
fi
# If the dispatched build was superseded on this exact revision, the artifacts —
# and the promotion input — come from the run that actually finished.
if [ -s "$work/signed x86 build.adopted" ]; then
    build_id="$(cat "$work/signed x86 build.adopted")"
    echo "signed build: adopted run $build_id"
fi

declare -A ref_of
editions=(moos)
if [ "$scope" = full ]; then editions+=(moos-nvidia moos-cloud); fi
for edition in "${editions[@]}"; do
    gh run download "$build_id" -n "moos-candidate-proof-$edition" -D "$work/$edition" >/dev/null
    proof="$work/$edition/candidate.txt"
    repository="$(sed -n 's/^repository=//p' "$proof")"
    digest="$(sed -n 's/^digest=//p' "$proof")"
    [ "$(sed -n 's/^scope=//p' "$proof")" = "$scope" ] \
        && [[ "$repository" =~ ^ghcr\.io/[a-z0-9._-]+/${edition}$ ]] \
        && [ "$(sed -n 's/^revision=//p' "$proof")" = "$revision" ] \
        && [ "$(sed -n 's/^signature=//p' "$proof")" = verified ] \
        && [[ "$digest" =~ ^sha256:[0-9a-f]{64}$ ]] || {
            echo "release-candidate: $edition candidate proof is not a verified $revision digest" >&2
            exit 1
        }
    ref_of[$edition]="$repository@$digest"
    echo "candidate $edition: ${ref_of[$edition]}"
done

disk_id="$(dispatch build-disk.yml -f "image-ref=${ref_of[moos]}")"
if [ "$scope" = full ]; then
    nvidia_disk_id="$(dispatch build-disk.yml -f "image-ref=${ref_of[moos-nvidia]}")"
    cloud_disk_id="$(dispatch build-disk.yml -f "image-ref=${ref_of[moos-cloud]}")"
fi
iso_id="$(dispatch build-iso.yml -f "image_ref=${ref_of[moos]}")"
# ARM's main-push run already owns build, disk proof AND promotion. Reuse only
# that complete pipeline (never a scheduled run or a PR with skipped proof jobs).
# Read workflow-scoped API metadata again before adopting; a re-run must not
# become acceptable merely because the list response was captured earlier.
arm_id="$(gh_read run list --workflow build-arm.yml --branch "$ref" --limit 100 \
    --json databaseId,headSha,headBranch,status,conclusion,attempt,event \
    --jq "[.[] | select(.headSha == \"$revision\" and .headBranch == \"$ref\"
           and .attempt == 1
           and (.event == \"workflow_dispatch\" or (.event == \"push\" and .headBranch == \"main\"))
           and ((.status == \"completed\" and .conclusion == \"success\")
                or .status == \"queued\" or .status == \"in_progress\" or .status == \"waiting\"))][0].databaseId")" || exit 1
if [ -n "$arm_id" ] && [ "$arm_id" != null ]; then
    arm_state="$(gh_read run view "$arm_id" --json headSha,headBranch,event,attempt,status,conclusion \
        --jq ' [.headSha,.headBranch,.event,(.attempt|tostring),.status,(.conclusion // "pending")] | join(" ")')" || exit 1
    read -r arm_sha arm_branch arm_event arm_attempt arm_status arm_conclusion <<<"$arm_state"
    [ "$arm_sha" = "$revision" ] && [ "$arm_branch" = "$ref" ] && [ "$arm_attempt" = 1 ] || exit 1
    case "$arm_event:$arm_branch" in workflow_dispatch:*|push:main) ;; *) exit 1 ;; esac
    case "$arm_status:$arm_conclusion" in completed:success|queued:*|in_progress:*|waiting:*) ;; *) exit 1 ;; esac
    echo "ARM: reusing complete pipeline $arm_id on $revision; first-attempt success still required"
else
    arm_id="$(dispatch build-arm.yml)"
fi
pairs=("generic-qcow2:$disk_id" "iso:$iso_id" "arm:$arm_id")
x86_proofs=(generic-qcow2 iso)
if [ "$scope" = full ]; then
    pairs+=("nvidia-qcow2:$nvidia_disk_id" "cloud-qcow2:$cloud_disk_id")
    x86_proofs+=(nvidia-qcow2 cloud-qcow2)
fi
echo "proofs: ${pairs[*]}"

declare -A pid_of
for pair in "${pairs[@]}"; do
    wait_run "${pair#*:}" "${pair%%:*}" > "$work/${pair%%:*}.result" &
    pid_of[${pair%%:*}]=$!
done
# The x86 decision is made from the x86 proofs ONLY — the ARM result was already
# excluded from it, yet x86 promotion sat behind the ARM run anyway (45m18s of it in
# cycle E) waiting for an answer it then threw away. ARM is still dispatched, still
# waited for, and still reported: just after the decision it does not take part in.
x86_ok=1
for label in "${x86_proofs[@]}"; do
    status=0
    wait "${pid_of[$label]}" || status=$?
    cat "$work/$label.result"
    [ "$status" -eq 0 ] || x86_ok=0
done

promotion=(gh workflow run promote-x86.yml --ref main
    -f "revision=$revision" -f "build_run_id=$build_id" -f "disk_run_id=$disk_id"
    -f "scope=$scope" -f "iso_run_id=$iso_id")
if [ "$scope" = full ]; then
    promotion+=(-f "nvidia_disk_run_id=$nvidia_disk_id" -f "cloud_disk_run_id=$cloud_disk_id")
fi

if [ "$x86_ok" -ne 1 ]; then
    echo "release-candidate: at least one x86 proof failed; nothing is promoted" >&2
    exit 1
fi
printf 'promotion:'; printf ' %q' "${promotion[@]}"; echo
if [ "$promote" -eq 1 ]; then
    git fetch -q origin main
    [ "$(git rev-parse "$revision^{tree}")" = "$(git rev-parse 'origin/main^{tree}')" ] || {
        echo "release-candidate: main moved away from the candidate tree; start a new cycle" >&2
        exit 1
    }
    "${promotion[@]}"
fi

# ARM's own evidence, reported after the x86 decision it never gated.
wait "${pid_of[arm]}" || true
cat "$work/arm.result"
