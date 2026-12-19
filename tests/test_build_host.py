"""The two scripts that turn this repo into a running system.

Neither has run. What can be tested here is that they exist, that their shell
syntax is valid, and that every precondition the docs promise is actually
checked in the script rather than only written down: a host missing KVM should
be told in one line, not after a two hour build.
"""

import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/build-image.yml"
CAPTURE = ROOT / "tools/capture-screenshots.sh"
PUBLISH = ROOT / "tools/ci-publish.sh"
KEYS = ROOT / "tools/vm-keys.sh"
BUILD = ROOT / "tools/build-image.sh"
RUN = ROOT / "tools/run-vm.sh"
SHOT = ROOT / "tools/vm-screenshot.sh"
DOC = ROOT / "docs/building.md"


class TheScripts(unittest.TestCase):
    def test_they_are_executable(self):
        for path in (BUILD, RUN, SHOT, CAPTURE, KEYS, PUBLISH):
            self.assertTrue(path.is_file(), path)
            self.assertTrue(path.stat().st_mode & 0o111, "%s is not executable" % path)

    @unittest.skipUnless(shutil.which("sh"), "no shell")
    def test_their_syntax_is_valid(self):
        # The capture script is bash: it tees its own output into the artifacts
        # so a run that dies before its first photograph still leaves a reason.
        for path in (BUILD, RUN, SHOT, CAPTURE, KEYS, PUBLISH):
            shell = "bash" if path is CAPTURE else "sh"
            result = subprocess.run([shell, "-n", str(path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, "%s: %s" % (path.name, result.stderr))

    def test_the_guest_scripts_no_longer_claim_to_be_untested(self):
        # These have run: CI boots the image, waits for gdm, signs in and takes
        # the pictures. A header that still said UNTESTED would be wrong in the
        # other direction, and the next person would not trust the output.
        for path in (RUN, SHOT, CAPTURE, KEYS):
            self.assertNotIn("UNTESTED", path.read_text(encoding="utf-8"), path.name)


class ThePreconditions(unittest.TestCase):
    def test_the_build_refuses_without_root(self):
        body = BUILD.read_text(encoding="utf-8")
        self.assertIn('id -u', body)
        self.assertIn("mkosi is not installed", body)
        self.assertIn("MinimumVersion=26", body)
        self.assertIn("MIN_FREE_GB=60", body)
        self.assertIn('--min-free-gb', body)
        # The build has to refuse when it cannot reach the archive it will
        # actually download from. That host is read from mkosi.conf, so a check
        # naming one archive would pass while the build talked to another.
        self.assertIn("mirror_host", body)
        self.assertIn("no DNS for $mirror_host", body)
        # Two halves, and both matter. Iteration builds use the live archive
        # (it is the one the runner's apt uses, and the snapshot's slow hours
        # cost runs); a release build flips the one line back to the pinned
        # snapshot, so the release line has to stay in the comment ready to
        # swap in. Losing either half is the failure this protects against: no
        # default, no fast builds; no pin, no reproducible release.
        conf = (ROOT / "mkosi.conf").read_text(encoding="utf-8")
        self.assertRegex(conf, r"(?m)^Mirror=http://archive\.ubuntu\.com/ubuntu$",
                         "the default build uses the live archive")
        self.assertRegex(conf, r"(?m)^#\s+Mirror=http://snapshot\.ubuntu\.com/ubuntu/\d{8}T\d{6}Z$",
                         "the release line in the comment must still name the pinned snapshot")

    def test_the_vm_refuses_without_kvm_memory_or_firmware(self):
        body = RUN.read_text(encoding="utf-8")
        for needle in ("/dev/kvm", "nestedVirtualization", "MemAvailable", "OVMF", "qemu-system-x86_64"):
            self.assertIn(needle, body, needle)

    def test_the_vm_boots_uefi_with_kvm(self):
        body = RUN.read_text(encoding="utf-8")
        self.assertIn("-enable-kvm", body)
        self.assertIn("if=pflash", body)

    def test_the_docs_carry_the_numbers_and_the_wsl2_note(self):
        body = DOC.read_text(encoding="utf-8")
        for needle in ("60 GB", "4 GB", "/dev/kvm", "nestedVirtualization", "vm-screenshot.sh"):
            self.assertIn(needle, body, needle)


class TheWorkflow(unittest.TestCase):
    """The CI path is the only one that can actually build: it is the only
    environment with root, KVM and a disk. What can be checked here is that it
    frees space, says the real number, sets KVM up the way a runner needs, and
    uploads what it produced."""

    def setUp(self):
        import yaml

        self.text = WORKFLOW.read_text(encoding="utf-8")
        self.workflow = yaml.safe_load(self.text)
        self.steps = self.workflow["jobs"]["build"]["steps"]

    def step(self, name):
        for step in self.steps:
            if step.get("name") == name:
                return step["run"]
        self.fail("no step called %r" % name)

    def test_it_runs_on_a_hosted_runner_with_a_long_timeout(self):
        job = self.workflow["jobs"]["build"]
        self.assertEqual(job["runs-on"], "ubuntu-latest")
        self.assertGreaterEqual(job["timeout-minutes"], 300)

    def test_it_reports_the_real_disk_number_before_and_after(self):
        body = self.step("Free disk space")
        for directory in ("/usr/share/dotnet", "/opt/hostedtoolcache", "/usr/local/lib/android", "/opt/ghc", "/usr/lib/jvm"):
            self.assertIn(directory, body, directory)
        self.assertIn("before=", body)
        self.assertIn("after=", body)
        self.assertIn("GITHUB_STEP_SUMMARY", body)
        self.assertIn("FREE_GB=", body)

    def test_it_installs_a_mkosi_new_enough_for_the_repo(self):
        body = self.step("Install mkosi")
        self.assertIn("MinimumVersion=26", (ROOT / "mkosi.conf").read_text(encoding="utf-8"))
        self.assertIn("-ge 26", body)
        # mkosi is not on PyPI; it is installed from a git tag into a venv.
        # Pinned by commit, not by a tag: a tag can be moved, and a moved tag
        # means two builds of the same Zient commit are not the same build. The
        # log recording the version afterwards is not the same as preventing it.
        self.assertRegex(body, r"git\+https://github\.com/systemd/mkosi@[0-9a-f]{40}\"",
                         "mkosi must be pinned by commit, not by a tag")
        self.assertNotRegex(body, r"mkosi@v\d")
        self.assertIn("git ls-remote --tags", body)
        self.assertIn('installed=$(mkosi --version', body)
        self.assertNotIn("--quiet", body)
        self.assertIn("mkosi --version", body)
        # 24.04's python is externally managed: pip there refuses a system-wide
        # install, so mkosi goes into a venv and one symlink makes it work under
        # sudo, which resets PATH.
        self.assertIn("python3 -m venv", body)
        self.assertIn("/opt/mkosi-venv", body)
        self.assertIn("ln -sf /opt/mkosi-venv/bin/mkosi /usr/local/bin/mkosi", body)
        self.assertNotIn("--break-system-packages", body)

    def test_a_refused_push_is_loud_at_the_top_of_the_run(self):
        body = PUBLISH.read_text(encoding="utf-8")
        self.assertIn("::error title=zient-ci::", body)
        self.assertIn("Workflow permissions", body)
        self.assertIn("ci-push-failure.txt", body)
        self.assertIn("cat \"$work/push.err\"", body)

    def test_the_run_page_names_the_stage_it_reached(self):
        body = self.step("Announce the stage the run reached")
        self.assertIn("::error title=zient-ci::failed at:", body)
        self.assertIn("::notice title=zient-ci::reached:", body)
        self.assertIn("ci-push-failure.txt", body)

    def test_it_sets_kvm_up_the_way_a_runner_needs(self):
        body = self.step("Enable KVM and install qemu")
        self.assertIn('OPTIONS+="static_node=kvm"', body)
        self.assertIn("udevadm trigger", body)
        self.assertIn("[ -w /dev/kvm ]", body)
        self.assertIn("qemu-system-x86", body)
        self.assertIn("ovmf", body)

    def test_the_build_runs_as_root_with_the_measured_disk(self):
        body = self.step("Build the image")
        # sudo runs timeout, not the script directly, and that order matters:
        # timeout signals the child's whole process group, and only root can
        # signal the root-owned mkosi and apt processes it has to stop. The
        # script still runs as root, which is what this checks. The limit is
        # the backstop, not a budget: the stall watchdog stops a wedged build,
        # and timeout only catches something that prints forever.
        self.assertIn('sudo timeout --signal=TERM --kill-after=60s "$BUILD_BACKSTOP_SECONDS"', body)
        self.assertIn("tools/build-image.sh", body)
        # The watchdog is what stops a stuck build: it samples the log's size
        # and, when it has not grown for BUILD_STALL_SECONDS, names the last
        # line the build printed before stopping it.
        self.assertIn('wc -c < mkosi-build.log', body)
        self.assertIn('"$BUILD_STALL_SECONDS"', body)
        self.assertIn("the last line it printed was", body)
        self.assertIn("ci-facts/build-stall.txt", body)
        # It must not ask for exactly the space it just measured: a gigabyte
        # of drift between the two then fails the build, which is what happened
        # on run 36 ("need 123 GB, this has 122").
        self.assertNotIn('--min-free-gb "$FREE_GB"', body)
        # The build's output has to reach mkosi-build.log, because the failure
        # summary and the published tail both read that file. It goes through
        # the stamper rather than tee, so every line carries a time and a
        # silence prints one; the file is the stamper's --also.
        self.assertIn("--also mkosi-build.log", body)

    def publishes(self):
        return [(i, step) for i, step in enumerate(self.steps)
                if "ci-publish.sh" in str(step.get("run", ""))]

    def test_it_publishes_after_every_stage_not_only_at_the_end(self):
        publishes = self.publishes()
        self.assertGreaterEqual(len(publishes), 6, "one publish per stage")
        names = [step["name"] for _, step in publishes]
        self.assertIn("Publish status (checkout)", names)
        for stage in ("disk", "mkosi", "kvm", "build"):
            self.assertIn("Publish status (%s)" % stage, names, stage)
        self.assertIn("Publish the screenshots and the log tails", names)
        # The first one comes before any work, so a broken token is known in seconds.
        first_index = publishes[0][0]
        self.assertLess(first_index, 4)
        self.assertEqual(self.steps[0].get("uses", "").split("@")[0], "actions/checkout")

    def test_every_publish_runs_even_when_the_stage_failed(self):
        for _, step in self.publishes():
            self.assertEqual(step.get("if"), "always()", step["name"])

    def test_it_can_write_only_the_results_branch(self):
        self.assertEqual(self.workflow["permissions"], {"contents": "write"})
        body = PUBLISH.read_text(encoding="utf-8")
        self.assertIn("HEAD:$BRANCH", body)
        self.assertNotIn("HEAD:main", body)
        self.assertNotIn("push origin main", body)
        self.assertIn("x-access-token", body)

    def test_the_three_publish_outcomes_are_three_different_things(self):
        body = PUBLISH.read_text(encoding="utf-8")

        # 1. Nothing to show: no frames, or a frame whose bytes or hash cannot be
        #    read. The job fails, the branch keeps the last good artefacts, and
        #    the message names what was wrong.
        self.assertIn("frames that cannot be read", body)
        self.assertIn("no frames captured", body)
        nothing_to_show = body[body.index("if [ -n \"$unreadable\" ]"):]
        self.assertIn("exit 1", nothing_to_show[:600],
                      "a publish with nothing to show must fail the job")

        # 2. Nothing new: the tree this run would publish is the tree the branch
        #    already holds. Reported once and a success - a quiet run is not a
        #    broken one, and failing it would paint every quiet run red.
        nothing_new = body[body.index("nothing new to publish"):]
        self.assertIn("exit 0", nothing_new[:400],
                      "a publish with nothing new must not fail the job")

        # 3. Refused: auth, a protected branch, a non-fast-forward. The job
        #    fails and the remote's own words are printed, because a run that
        #    did not publish did not succeed.
        self.assertIn("403", body)
        self.assertIn("Workflow permissions", body)
        self.assertIn('cat "$work/push.err"', body)
        after_push = body[body.index('if [ "$pushed" = yes ]'):]
        self.assertIn("exit 1", after_push, "a run that did not publish did not succeed")

        # And a push refused earlier in the same run is not retried or reported
        # twice, which is what the marker file is for.
        self.assertIn("ci-push-blocked", body)

    def test_the_branch_keeps_each_run_but_stays_small(self):
        # The branch went from 6 MB to 207 MB by keeping every run's pictures in
        # its history, which is why each publish rebuilds the tree as one commit.
        # That fix had a cost nobody saw until run 50216083512: the tree only
        # holds the newest run, so a run's evidence vanished the moment the next
        # one published. Now each run is copied under runs/<run>/, the top level
        # still holds the newest one for every existing reader, and the number of
        # run directories is bounded so the tree cannot grow without limit.
        body = PUBLISH.read_text(encoding="utf-8")
        self.assertIn("status.md", body)
        self.assertIn('runs/$RUN', body)
        self.assertIn("KEEP_RUNS", body)
        self.assertIn('head -n "-$keep"', body)
        # Screenshots and log tails only arrive at the end.
        final_block = body[body.index("if [ \"$FINAL\" -eq 1 ]"):body.index("else\n    # The measured numbers")]
        self.assertIn("screenshots/*.png", final_block)
        self.assertIn("build-tail.txt", final_block)

    def test_each_stage_still_leaves_a_line_so_a_failure_names_where_it_died(self):
        for name in ("Free disk space", "Install mkosi", "Enable KVM and install qemu", "Build the image"):
            self.assertIn('mark "start:', self.step(name), name)
            self.assertIn('mark "done:', self.step(name), name)

    def test_the_measurements_reach_the_branch(self):
        self.assertIn("free_after_gb", self.step("Free disk space"))
        self.assertIn("kvm_present", self.step("Enable KVM and install qemu"))
        self.assertIn("mkosi_version", self.step("Install mkosi"))
        self.assertIn("ci-facts/*.txt", PUBLISH.read_text(encoding="utf-8"))

    def test_it_keeps_a_manual_trigger_with_an_input(self):
        triggers = self.workflow[True] if True in self.workflow else self.workflow["on"]
        self.assertIn("workflow_dispatch", triggers)
        self.assertIn("capture", triggers["workflow_dispatch"]["inputs"])
        self.assertIn(".github/workflows/build-image.yml", triggers["push"]["paths"])
        self.assertIn("tools/ci-publish.sh", triggers["push"]["paths"])

    def test_it_boots_headless_and_uploads_what_it_got(self):
        self.assertIn("capture-screenshots.sh", self.step("Boot headless and take the four screenshots"))
        upload = [s for s in self.steps if s.get("uses", "").startswith("actions/upload-artifact")][0]
        self.assertEqual(upload["if"], "always()")
        self.assertIn("screenshots/*.png", upload["with"]["path"])
        self.assertIn("mkosi-build.log", upload["with"]["path"])
        self.assertIn("ci-facts/*.txt", upload["with"]["path"])


class TheCapture(unittest.TestCase):
    def test_the_guest_is_headless_and_not_emulated_unless_it_must_be(self):
        body = RUN.read_text(encoding="utf-8")
        self.assertIn("--headless", body)
        self.assertIn("-display none -vnc none", body)
        self.assertIn("--allow-tcg", body)
        self.assertIn("-accel tcg", body)

    def test_a_stage_log_that_stopped_short_is_a_failed_capture(self):
        # Run 206 published ten frames and a stage.txt that ended at blur-smoke,
        # and the capture called itself complete: the smoke test locks the
        # session, so every stage after it - the journal read among them - never
        # ran, and the run still read green. The last stage is "done", and the
        # stages that carry the evidence the job exists for are marked required
        # in the guest's own stage-order.txt.
        body = CAPTURE.read_text(encoding="utf-8")
        order = (ROOT / "mkosi.extra/usr/lib/zient/capture/stage-order.txt").read_text(encoding="utf-8")
        required = []
        for line in order.splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            name, _, flags = line.partition("\t")
            if "required" in flags.split():
                required.append(name.strip())
        for name in ("journal-early", "odd-types", "blur-smoke", "store-drawn",
                     "sequence-complete"):
            self.assertIn(name, required, "%r is not required in stage-order.txt" % name)
        # "done" is behind the lock the smoke test takes, so it is never written
        # and cannot be required: a required stage that can never appear makes
        # every run red for a reason that is not a fault.
        self.assertNotIn("done", required)
        # The check reads that list rather than carrying its own copy of it.
        self.assertIn('ORDER="$SHARE/stage-order.txt"', body)
        self.assertIn('done < "$ORDER"', body)
        self.assertNotIn("for required in", body,
                         "the check has its own list again; it must read stage-order.txt")
        self.assertIn("the stage sequence stopped after", body)
        # The end of the sequence is the marker plus the smoke test, and each
        # half without the other is named rather than rounded up.
        self.assertIn('if [ ! -f "$SHARE/$name" ]', body)
        self.assertIn("the run died between the last frame and the lock", body)
        self.assertIn("the session was locked without a completion marker", body)
        self.assertIn("stage:$name", body)
        # It fails the run rather than printing a note above a green summary.
        tail = body.split('ORDER="$SHARE/stage-order.txt"', 1)[1]
        self.assertIn('die "the capture is incomplete', tail)

    def test_a_blank_frame_is_retried_rather_than_uploaded(self):
        body = SHOT.read_text(encoding="utf-8")
        self.assertIn("--retry", body)
        self.assertIn("-gt 24", body)
        self.assertIn("--retry", CAPTURE.read_text(encoding="utf-8"))

    def test_the_shots_are_the_ones_the_brief_asks_for(self):
        body = CAPTURE.read_text(encoding="utf-8")
        for name in ("0-boot.png", "1-firstrun.png", "2-desktop.png",
                     "3-overview.png", "4-window.png", "5-store.png"):
            self.assertIn(name, body)

    def test_the_guest_writes_its_own_pictures_into_the_share(self):
        # Runs 77, 79 and 81 lost their pictures to a console session that never
        # started. The guest now writes each picture into the shared directory
        # as it takes it, and stage.txt says which stage it reached.
        capture = CAPTURE.read_text(encoding="utf-8")
        self.assertIn('--share "$SHARE"', capture)
        self.assertIn("stage.txt", capture)
        sequence = (ROOT / "mkosi.extra/usr/lib/zient/capture/zient-capture-run").read_text(encoding="utf-8")
        for shot in ("1-firstrun.png", "2-desktop.png", "8-fullscreen.png"):
            self.assertIn(shot, sequence)
        self.assertIn("org.gnome.Shell.Screenshot", sequence)

    def test_the_store_is_photographed_when_it_says_it_is_drawn(self):
        # Run 123 published an empty desktop as 5-store.png after an 18-second
        # wait: the wait went on the process starting and the window arrived
        # after the photograph. The store now writes a marker once the
        # compositor has its first frame, and the capture waits for that.
        capture = CAPTURE.read_text(encoding="utf-8")
        sequence = (ROOT / "mkosi.extra/usr/lib/zient/capture/zient-capture-run").read_text(encoding="utf-8")
        store = (ROOT / "mkosi.extra/usr/lib/zient/store/storewindow.py").read_text(encoding="utf-8")
        self.assertIn("store-ready", store)
        self.assertIn("store-ready", sequence)
        self.assertNotIn("sleep 18", sequence)
        # And a handshake, not a delay: the guest waits for the host to say the
        # frame is saved before it moves on to the stage that maximizes.
        self.assertIn("shot-store-drawn.done", sequence)
        self.assertIn("shot-$name.done", capture)
        # The file manager gets its own stage and the same handshake.
        self.assertIn('stage "files-drawn"', sequence)
        self.assertIn("shot-files-drawn.done", sequence)
        self.assertIn('stage "store-drawn"', sequence)
        # The stage frame takes the name people look for; the timed frames are
        # named as the fallbacks they are.
        self.assertIn('"$name" = "store-drawn"', capture)
        self.assertIn("5-store.png", capture)
        for fallback in ("fallback-1-firstrun.png", "fallback-5-store.png"):
            self.assertIn(fallback, capture)

    def test_keys_reach_the_guest_through_the_monitor(self):
        body = KEYS.read_text(encoding="utf-8")
        self.assertIn("sendkey", body)
        self.assertIn("meta_l", body)
        self.assertIn("ret", body)


class TheBuildFixes(unittest.TestCase):
    """Fixes that were made on the repository and then lost to a snapshot, so
    each one gets a test here: a tarball that drops them now fails loudly."""

    def test_the_mkosi_version_is_parsed_as_a_major(self):
        # "mkosi 27.1" has to become 27, or the numeric comparison fails.
        for path in (ROOT / "tools/build-image.sh", WORKFLOW):
            body = path.read_text(encoding="utf-8")
            self.assertIn("cut -d. -f1", body, path.name)

    def test_the_runner_installs_the_tools_mkosi_needs_one_by_one(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        start = text.index("Enable KVM and install qemu")
        body = text[start:text.index("Publish status (kvm)", start)]
        self.assertIn("debian-archive-keyring", body)
        self.assertIn("ubuntu-keyring", body)
        self.assertIn("systemd-repart", body)
        # A single apt call fails the whole step if one package is unavailable.
        self.assertIn("for p in $TOOLS", body)
        self.assertIn("sudo chmod 666 /dev/kvm", body)

    def test_the_build_decompresses_the_image_and_makes_it_readable(self):
        body = BUILD.read_text(encoding="utf-8")
        self.assertIn("zstd -d --rm", body)
        self.assertIn('chmod 644 "$image"', body)

    def test_the_build_does_not_use_a_tools_tree_or_cap_the_root(self):
        conf = (ROOT / "mkosi.conf").read_text(encoding="utf-8")
        self.assertIn("ToolsTree=", conf)
        self.assertNotIn("ToolsTree=default", conf)
        repart = (ROOT / "mkosi.repart/10-root.conf").read_text(encoding="utf-8")
        self.assertNotIn("SizeMaxBytes", repart)


class TheReferenceVersion(unittest.TestCase):
    """The design reference has a version and a date, so it cannot drift into
    "macOS" in the abstract and quietly mean whatever was current in 2025."""

    def test_the_language_doc_names_the_macos_version_and_its_sources(self):
        body = (ROOT / "docs/design-language.md").read_text(encoding="utf-8")
        self.assertIn("Golden Gate", body)
        self.assertIn("27.2.1", body)
        self.assertIn("support.apple.com/en-us/109033", body)
        self.assertIn("macrumors.com/2026/12/07", body)

    def test_the_brief_is_in_the_repo_and_titled_for_the_current_version(self):
        body = (ROOT / "docs/macos-design-brief.md").read_text(encoding="utf-8")
        self.assertTrue(body.splitlines()[0].endswith("macOS 27 Golden Gate and Windows 11"))
        self.assertIn("Tahoe", body)


class TheFrameGuard(unittest.TestCase):
    """A frame that did not change is not proof that the screen did.

    Run 383 published a languages-step frame that was the country list: the
    click it followed had been refused, nothing on screen had changed, and the
    file was read as proof of a step nobody had seen. The run was red for the
    pointer, and would have been green on the picture alone.
    """

    def test_a_stage_that_must_change_the_screen_is_held_to_it(self):
        body = CAPTURE.read_text(encoding="utf-8")
        order = (ROOT / "mkosi.extra/usr/lib/zient/capture/stage-order.txt").read_text(encoding="utf-8")
        # The flag exists, the host reads it from the guest's own list rather
        # than from a second copy here, and the two clicks that move the wizard
        # on carry it.
        self.assertIn("stage_changes()", body)
        self.assertIn('done < "$SHARE/stage-order.txt"', body)
        self.assertIn('*" changes "*)', body)
        flagged = []
        for line in order.splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            name, _, flags = line.partition("\t")
            if "changes" in flags.split():
                flagged.append(name.strip())
        self.assertIn("click-region-arrow", flagged)
        self.assertIn("click-languages-arrow", flagged)

    def test_a_repeated_frame_fails_the_run_instead_of_publishing(self):
        body = CAPTURE.read_text(encoding="utf-8")
        self.assertIn(".frame-identical", body)
        self.assertIn("so the screen never changed", body)
        self.assertIn("so the click changed nothing on screen", body)
        # A marker, turned into a failed run by the same summary that fails a
        # pointer that never reached its target.
        self.assertIn('incomplete="$incomplete frame(identical:', body)
        self.assertLess(body.index(".frame-identical"),
                        body.index('incomplete="$incomplete frame(identical:'))


class TheFollowWindow(unittest.TestCase):
    """The host gives up on a silent guest, not on a slow one.

    A flat five minutes was enough until the wizard grew two more steps and the
    Appearance panel. Run 387 hit it at 04:45:32 with the sequence still running,
    and the summary reported the guest's sequence as stopped - the host's own
    cutoff written down as the guest's fault.
    """

    def test_the_window_is_silence_and_not_total_time(self):
        body = CAPTURE.read_text(encoding="utf-8")
        reset = body.index("seen=$total")
        self.assertIn("deadline=$((SECONDS + 180))", body[reset:reset + 220],
                      "the deadline is not reset when the guest publishes a stage")
        self.assertNotIn("deadline=$((SECONDS + 300))", body)


class TheRecord(unittest.TestCase):
    def test_the_verification_doc_points_at_the_only_real_evidence(self):
        # Nothing has booted. The doc has to say where the evidence will appear,
        # so the next person looks at the branch instead of at the rig output.
        body = (ROOT / "docs/verification.md").read_text(encoding="utf-8")
        self.assertIn("ci-results", body)
        self.assertIn("never been booted", body)
        self.assertIn("docs/building.md", body)


if __name__ == "__main__":
    unittest.main()
