"""The setup-exe builder (NEXT-CONNECT 108), with MUST-FAILs. The compiler is a STAND-IN here (a script that writes a file where the real one would), so this proves the builder's own rules:
what it refuses, what the generated Inno script says and does not say, and what it records. The real compile-and-install test needs Inno Setup itself (a Ryan-approved download) and is a separate run.

    python tools/check-app-installer.py [<scratch base folder on D:>]
"""
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_app_installer as mai              # noqa: E402
import make_app_bundle as mab                 # noqa: E402
import verify_bundle as vb                    # noqa: E402

BASE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="app-installer-check-"))
BASE.mkdir(parents=True, exist_ok=True)
FAILS = []


def check(c, what):
    print(("  ok   " if c else "  FAIL ") + what, flush=True)
    if not c:
        FAILS.append(what)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fresh(name):
    d = BASE / name
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    return d


def make_bundle(root):
    """A small fake bundle in the real shape: app files under the app folders, a big file by size in the manifest, BUNDLE-MANIFEST.json and SHA256SUMS.txt."""
    b = root / "bundle"
    (b / "tools").mkdir(parents=True)
    (b / "ryagram").mkdir()
    (b / "python").mkdir()
    shutil.copy2(HERE / "verify_bundle.py", b / "tools" / "verify_bundle.py")
    (b / "tools" / "desktop_maker.py").write_text("# stand-in; the real one has chosen_folders\nprint('app')\n")
    (b / "ryagram" / "engine.py").write_text("print('engine')\n")
    (b / "python" / "python.exe").write_bytes(b"MZ" + b"0" * 5000)
    mab.write_start_files(b, has_model=True, for_setup=True, support_text="PLACEHOLDER support words")             # the REAL start files, as the builder writes them (the setup is only allowed to wrap a bundle that reads the folder settings)
    (b / "models").mkdir()
    (b / "films").mkdir()
    (b / "work").mkdir()
    sums = {}
    for p in sorted(b.rglob("*")):
        rel = p.relative_to(b).as_posix()
        if p.is_file() and rel.split("/")[0] in ("ryagram", "tools", "recipes", "docs") or rel in ("Open Ryagram.bat", "START-HERE.txt", mab.FINDER_BAT):
            sums[rel] = sha(p)
    large = {"python/python.exe": {"bytes": 5002, "sha256": sha(b / "python" / "python.exe")}}
    (b / "BUNDLE-MANIFEST.json").write_text(json.dumps({"schema": "ryagram.app-bundle/0", "app_head": "a" * 40, "large_files": large, "downloads_made": 0}, indent=1), encoding="utf-8")
    sums["BUNDLE-MANIFEST.json"] = sha(b / "BUNDLE-MANIFEST.json")
    (b / "SHA256SUMS.txt").write_text("".join(f"{h}  {rel}\n" for rel, h in sorted(sums.items())), encoding="utf-8", newline="\n")
    assert vb.check(b) == [], vb.check(b)
    return b


def make_stub(root, rc=0, write=True):
    """A stand-in for ISCC.exe: reads OutputDir and OutputBaseFilename from the script it is given and writes that file (or does not)."""
    py = root / f"stub{rc}{'w' if write else 'n'}.py"
    py.write_text(
        "import sys, re\nfrom pathlib import Path\niss = Path(sys.argv[-1]).read_text()\n"
        "out = re.search(r'^OutputDir=(.*)$', iss, re.M).group(1); name = re.search(r'^OutputBaseFilename=(.*)$', iss, re.M).group(1)\n"
        + ("Path(out, name + '.exe').write_bytes(b'MZ-setup-' + iss.encode())\n" if write else "")
        + f"print('compiled'); sys.exit({rc})\n")
    bat = root / f"iscc{rc}{'w' if write else 'n'}.bat"
    bat.write_text(f'@"{sys.executable}" "{py}" %*\r\n')
    return bat


THUMB = "AA" * 20
GOOD_SIG = lambda p: "Valid|CN=Pyrsys B.V., O=Pyrsys B.V., S=Noord-Holland, C=NL|" + THUMB          # noqa: E731
FAKE_SIG = lambda p: "Valid|CN=Somebody Else|" + THUMB                                        # noqa: E731
NO_SIG = lambda p: "NotSigned|"                                                       # noqa: E731
BAD_SIG = lambda p: "HashMismatch|CN=Pyrsys B.V.|" + THUMB
WRONG_THUMB = lambda p: "Valid|CN=Pyrsys B.V., O=Pyrsys B.V., C=NL|" + "BB" * 20
LOOKALIKE = lambda p: "Valid|CN=NotPyrsys B.V. Ltd, O=Pyrsys B.V. Impostor|" + THUMB                                  # noqa: E731


def attempt(root, name, **over):
    out = root / name
    kw = dict(bundle=over.pop("bundle"), iscc=over.pop("iscc"), out=over.pop("out", out), version=over.pop("version", "7"), allow_any_drive=True,
              signature_runner=over.pop("sig", GOOD_SIG), check_name=False)
    kw["check_folder"] = over.pop("check_folder", False)          # the stand-in compiler's folder is not Inno's; the folder rule has its own rows below
    pins = over.pop("pins", None)
    if pins is None:
        pins = {sha(kw["iscc"]): {"thumbprint": THUMB}} if Path(kw["iscc"]).is_file() else {}
    kw["compiler_pins"] = pins
    kw.update(over)
    out = kw["out"]
    try:
        return mai.build(kw.pop("bundle"), kw.pop("iscc"), kw.pop("out"), kw.pop("version"), **kw), None, out
    except mai.Refused as e:
        return None, str(e), out


def main():
    root = fresh("w")
    print("a good build (the compiler is a stand-in)")
    b = make_bundle(root)
    stub = make_stub(root)
    before = {p.relative_to(b).as_posix(): sha(p) for p in b.rglob("*") if p.is_file()}
    info, err, out = attempt(root, "o1", bundle=b, iscc=stub)
    check(info and not err and (out / "Ryagram-Setup-7.exe").is_file(), f"the setup file is made with the exact name Ryagram-Setup-<version>.exe ({err})")
    man = json.loads((out / "SETUP-MANIFEST.json").read_text())
    check(man["sha256"] == sha(out / "Ryagram-Setup-7.exe") and man["bytes"] == (out / "Ryagram-Setup-7.exe").stat().st_size and man["bundle_manifest_sha256"] == sha(b / "BUNDLE-MANIFEST.json")
          and man["app_head"] == "a" * 40 and man["signed"] is False and man["downloads_made"] == 0, "SETUP-MANIFEST.json records the setup hash and size, the bundle manifest hash, the app head, signed false, downloads 0")
    check(before == {p.relative_to(b).as_posix(): sha(p) for p in b.rglob("*") if p.is_file()}, "the bundle folder is not changed by wrapping it")
    iss = (out / "app.iss").read_text(encoding="ascii")
    check("AppId={{635FB146-7DBF-4396-BC2B-20E4C5154435}" in iss and mai.APP_ID == "635FB146-7DBF-4396-BC2B-20E4C5154435" and "PrivilegesRequired=lowest" in iss and "DefaultDirName={code:DefaultFolder}" in iss and "{localappdata}\\Programs\\Ryagram" in iss and "Result := 'D:" not in iss and "DirExistsWarning=no" in iss and "AppVersion=0.1 Beta" in iss,
          "the script: fixed AppId (upgrades in place), no administrator prompt, the program folder offered is a NEW folder under the person's own user folder and never a drive folder such as D:\\Ryagram (Ryan's walk, WORKER C1), and Installed apps shows 0.1 Beta, not the build label (C4)")
    body_def = iss[iss.index("function DefaultFolder"):iss.index("function FolderProblem")] if iss.index("function DefaultFolder") < iss.index("function FolderProblem") else ""
    check("EarlierInstallFolder" in body_def and "FolderHasFiles(Result)" in body_def and "N < 50" in body_def and "GetDriveType" not in body_def,
          "MUST-FAIL (WORKER C1): the offered program folder skips any name that already holds files (Ryagram 2, 3 ...), takes an earlier install's own folder when Inno has a record, and never looks at a drive")
    check("Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{" + mai.APP_ID + "}_is1" in iss and "Inno Setup: App Path" in iss and "function IsEarlierInstall" in iss,
          "an 'earlier Ryagram' is Inno's own uninstall record for this AppId, read from the registry, and nothing else")
    check(f"Source: \"{str(b)}\\*\"" in iss and f"OutputDir={out}" in iss and "OutputBaseFilename=Ryagram-Setup-7" in iss, "the script wraps exactly this bundle and writes into exactly this folder")
    check("{autoprograms}\\Ryagram" in iss and 'Filename: "{app}\\Open Ryagram.bat"' in iss, "one Start menu entry that runs Open Ryagram.bat")
    run_lines = re.findall(r"^\[Run\]\r?\n((?:(?!\[).+\r?\n)+)", iss, re.M)
    run_entries = [l for l in (run_lines[0].splitlines() if run_lines else []) if l.strip()]
    check(not re.search(r"^\[(Registry|UninstallRun|Tasks|InstallDelete)\]", iss, re.M) and not re.search(r"(?i)startup|runonce|autostart|service|fileassoc|ChangesAssociations|DownloadTemporaryFile|wininet|http", iss),
          "MUST-FAIL: no [Registry], no [UninstallRun], no tasks, no auto-start, no service, no file association, no download code in the script")
    check(len(run_entries) == 1 and run_entries[0].startswith('Filename: "{app}\\Open Ryagram.bat"') and "Flags: postinstall nowait skipifsilent shellexec runminimized" in run_entries[0] and 'Description: "Open Ryagram now"' in run_entries[0],
          "the ONLY [Run] line is the first start: a ticked 'Open Ryagram now' box on the last page, minimized, never in an unattended install, and it runs only Open Ryagram.bat in the install folder")
    check("function AskDeleteBoxes" in iss and "CreateCustomForm(" in iss and "BoxFilms.Caption := 'Delete the films I made'" in iss and "BoxFilms.Checked := False" in iss
          and "Delete Ryagram''s work files and the listening model'" in iss and "BoxWork.Checked := True" in iss and "Everything in this folder is deleted: " in iss and "Anything you leave unticked is kept." in iss,
          "the uninstaller shows TWO TICK BOXES in Ryan's words: films UNticked, work files and the listening model ticked, and says that everything in the films folder goes (Ryan 11-29)")
    check("try" in iss.split("function AskDeleteBoxes")[1] and "except" in iss.split("function InitializeUninstall")[1].split("procedure CurUninstallStepChanged")[0] and "Shown := 0;" in iss and "if Shown = 0 then" in iss and "Delete the films you made?" in iss and "MB_DEFBUTTON2" in iss and iss.count("Choose No to keep them.") == 2
          and "Films: kept, in " in iss and "Work files and the listening model: deleted." in iss and "Ryagram has been removed." in iss and "{param:DELETEFILES|ask}" in iss,
          "MUST-FAIL guard: if the tick-box form cannot be made on a computer, the two plain questions (films default No) appear instead, never a crash; closing the window another way keeps everything; one last message says what was kept and what was deleted")
    init_ = iss.split("function InitializeUninstall")[1].split("procedure CurUninstallStepChanged")[0]
    check("Cancel.ModalResult := mrCancel" in iss and "if Shown = 2 then" in init_ and "Result := False" in init_ and "AskDeleteBoxes(FilesAtUninstall" in init_ and "AskDeleteBoxes" not in iss.split("procedure CurUninstallStepChanged")[1],
          "ORDER (Ryan 11-30): the tick boxes are asked in InitializeUninstall, BEFORE anything is removed; Cancel or closing the window answers 2 and the uninstall stops with nothing removed; the removal step only acts on the answer; silent uninstalls never show it")
    check("UninstallSilent" in init_ and "AskedUnattended" in init_ and "ConfirmUninstall=Remove %1 from this computer?" in iss, "a silent uninstall never shows the window (it keeps everything unless /DELETEFILES=yes), and Inno's own confirmation says what is true: it no longer says completely remove all of its components")
    prep_ = iss.split("function PrepareToInstall")[1].split("function HexLetter")[0]
    run_ = iss.split("function RyagramRunningIn")[1].split("function CloseRyagramFirst")[0]
    ask_ = iss.split("function CloseRyagramFirst")[1].split("function PrepareToInstall")[0]
    check("StartsWith($p, [StringComparison]::OrdinalIgnoreCase)" in run_ and "Get-Process" in run_ and "unins*" in run_ and "StringChangeEx(P, " in run_ and "ewWaitUntilTerminated" in run_ and "Result := (Code = 1)" in run_ and "SW_HIDE" in run_,
          "RUNNING-APP GUARD (WORKER walk 3, 12-02): one detector looks for any program started from inside the Ryagram program folder (python.exe and ffmpeg.exe of the black window), compares the folder name as plain text (no wildcard), leaves out the uninstaller's own files, doubles a quote in the folder name, and reads only the exit code")
    check("MB_OKCANCEL" in ask_ and "IDCANCEL" in ask_ and "while RyagramRunningIn(Dir) do" in ask_ and "Result := False" in ask_ and "Press Cancel to stop and leave everything as it is." in ask_ and "Close its small black window" in ask_ and "Stop-Process" not in iss and "taskkill" not in iss.lower() and "TerminateProcess" not in iss,
          "MUST-FAIL guard: the person is ASKED to close Ryagram and it is looked at again after each OK; Cancel stops; setup never ends a program for the person (a film could be half built)")
    init2_ = iss.split("function InitializeUninstall")[1].split("procedure CurUninstallStepChanged")[0]
    check(0 <= init2_.find("RyagramRunningIn(App)") < init2_.find("RecordedFilesFolder(App)") < init2_.find("AskDeleteBoxes(") and "CloseRyagramFirst(App, 'removed')" in init2_ and init2_.split("CloseRyagramFirst(App, 'removed')")[1].split("Exit;")[0].count("Result := False") == 1 and "if UninstallSilent then" in init2_.split("RecordedFilesFolder(App)")[0],
          "ORDER: the uninstaller looks for a running Ryagram FIRST, before it reads anything or shows the tick boxes; Cancel stops with nothing removed; a silent uninstall writes the reason to the log and stops (nobody to ask)")
    check("RyagramRunningIn(WizardDirValue)" in prep_ and "CloseRyagramFirst(WizardDirValue, 'updated')" in prep_ and "if WizardSilent then" in prep_.split("RyagramRunningIn(WizardDirValue)")[1].split("CloseRyagramFirst")[0] and "Abort;" in prep_.split("RyagramRunningIn(WizardDirValue)")[1].split("CloseRyagramFirst")[0] and "Nothing was changed." in prep_,
          "UPGRADE: before the first file is copied, setup asks the person to close a running Ryagram; an unattended install writes the reason to the log and stops; nothing is changed either way")
    check('Flags: runminimized' in iss.split("[Icons]")[1].split("[Run]")[0] and "{autoprograms}\\Ryagram" in iss, "the Start menu entry opens Ryagram minimized (a black window stays open while it runs)")
    check("FinishedLabel=" in iss and "never updates itself" in iss and "uselai.com" in iss and "No password is typed into Ryagram" in iss and "signature" not in iss.lower(),
          "the last page says the first start shows a code to approve on uselai.com, that no password is typed, and that Ryagram never updates itself (RENDERER 8)")
    check(out.joinpath("app.iss").read_bytes().isascii(), "the script is plain ASCII")
    # an unattended install (or a folder given by /DIR=) is checked too, and stops quietly instead of waiting for a person at a message box
    check("function PrepareToInstall" in iss and iss.count("FolderProblem(RemoveBackslashUnlessRoot(WizardDirValue))") == 2 and "(Result <> '') and WizardSilent" in iss and "Abort;" in iss
          and "(CurPageID = wpSelectDir) and (not WizardSilent)" in iss, "MUST-FAIL: the same folder test also runs at the install step, and an unattended refusal logs the reason and aborts (no message box to wait on)")
    # CC1 23:32 HIGH-1: the setup and the uninstaller never touch a person's own files
    check("function NextButtonClick" in iss and "wpSelectDir" in iss and "BUNDLE-MANIFEST" not in iss and "already has files in it and was not made by an earlier Ryagram setup" in iss and "FolderHasFiles(Dir) and (not IsEarlierInstall(Dir))" in iss,
          "MUST-FAIL (HIGH-1a, WORKER C1): the folder page refuses a folder that already has files unless Inno's own record says an earlier Ryagram setup made it; a copy of BUNDLE-MANIFEST.json in someone's folder proves nothing, in one plain sentence")
    check(not re.search(r"DelTree\(\s*App\s*,", iss) and "RemoveBackslash" in iss and "RemoveDir(App)" in iss,
          "MUST-FAIL (HIGH-1b): the uninstaller never deletes the whole install folder; it removes films, work and models by name, then the folder only if it is empty")
    check("function IsKeptFolder" in iss and "RYAGRAM-FOLDER.txt" in iss and "not IsKeptFolder(Dir, FindRec.Name)" in iss and iss.count("uninsneveruninstall") == 5,
          "CC1 LOW (23:44): films, work and models are accepted for a reinstall ONLY when Ryagram's marker is inside (the setup writes it, flagged to survive an uninstall that keeps the files); the two films and work folders are made with the same flag")
    body_ = iss[iss.index("function IsKeptFolder"):iss.index("function FolderHasFiles")]
    check("FileExists(Dir + '" + chr(92) + "' + Name + '" + chr(92) + "RYAGRAM-FOLDER.txt')" in body_ and "SameText(Name, 'films')" in body_,
          "MUST-FAIL (CC1 23:44): a folder named films, work or models counts as Ryagram's only if the marker file is inside it (its name alone is not enough)")
    check((out / "RYAGRAM-FOLDER.txt").is_file() and "Ryagram" in (out / "RYAGRAM-FOLDER.txt").read_text(encoding="ascii"), "the builder writes the marker file next to the script")
    check("procedure DeleteIfOurs" in iss and "FileExists(AddBackslash(Base) + Name + '\\RYAGRAM-FOLDER.txt')" in iss and iss.count("DelTree(") == 1 and iss.index("DelTree(") > iss.index("FileExists(AddBackslash(Base) + Name + '\\RYAGRAM-FOLDER.txt')")
          and iss.count("DeleteIfOurs(") == 4 and "DeleteIfOurs(FilesAtUninstall, 'films')" in iss and "DeleteIfOurs(FilesAtUninstall, 'work')" in iss and "DeleteIfOurs(App, 'models')" in iss,
          "MUST-FAIL (CC1 23:44): the uninstaller deletes a folder only when the marker is inside it; the single DelTree is behind that test, and every folder it names (films and work where the person chose, models) goes through it")
    check("GetDriveType(Root) = 3" in iss and "GetDriveType('D:" not in iss, "LOW-4: a drive is offered only when it is a fixed disk (not a USB stick or a card), and only for the films and work folder, never for the program folder")
    check("function FilesFolderReused" in iss and "from an earlier Ryagram. They will be used again and kept as they are." in iss and "GetPreviousData('FilesFolder', '')" in iss and "are used again and kept" in iss[iss.index("function UpdateReadyMemo"):iss.index("function IsKeptFolder")],
          "a films-and-work folder that already holds Ryagram's own folders from an earlier run is said so in words (a Yes or No question, and on the ready page), except on an upgrade of the same install (WORKER C2)")
    check("Command Prompt" in iss and "in the folder called models, not in Downloads" in iss, "the last page says what the black window is and where the listening model is saved (WORKER C5, C6)")

    print("\nthe films-and-work folder page (RENDERER item 1, CONNECT 11-28)")
    import desktop_maker as dm
    check("CreateInputDirPage(wpSelectDir, 'Where should your films go?'" in iss and "FilesPage.Add('')" in iss and "{param:FILESDIR|}" in iss and "GetPreviousData('FilesFolder'" in iss and "SetPreviousData(PreviousDataKey, 'FilesFolder'" in iss,
          "the wizard has one extra page, after the program folder, with a Browse control (an input-folder page); /FILESDIR= fills it for an unattended install, and an upgrade starts from the earlier choice")
    body_df = iss[iss.index("function DefaultFilesFolder"):iss.index("function FilesDir")]
    check("function VideosFolder" in iss and "GetShellFolderByCSIDL($000E, False)" in iss and "VideosFolder + '"+chr(92)+"Ryagram files'" in body_df and "{%USERPROFILE|}" in iss,
          "the default is Ryagram files inside the person's OWN Videos folder (where Windows keeps it for this person), not a D: drive for everyone (Ryan 11-30)")
    check("Ord('D') to Ord('Z')" not in iss and "Result := Root +" not in body_df and "(Free < 10000000000)" in body_df and "BestFree := 10000000000" in body_df and "(Free > BestFree)" in body_df and "GetDriveType(Root) = 3" in body_df and "Best := Root;" in body_df,
          "MUST-FAIL guard: another drive is offered ONLY when the drive that would hold the Videos folder has under about 10 GB free, then the fixed disk with the MOST free room that has more than 10 GB, and never by drive letter order (no D: for everyone); only DRIVE_FIXED, so never a USB stick, a card, a disc drive or a network drive")
    check("function IsLocalFixedPath" in iss and "IsLocalFixedPath(Result)" in iss.split("function VideosFolder")[1].split("function DefaultFilesFolder")[0], "a Videos folder that is a network name or on a removable or disc drive is not used: the Videos folder in the user folder is")
    check("if IsInside(FilesDir, VideosFolder) then" in iss and "Your films and work files will go in your Videos folder:" in iss and "Use this folder? Choose No to pick a folder on another drive." in iss and iss.count("drive Windows runs from") == 1,
          "the C: warning is SOFT for the Videos default (a plain note, Yes on the keyboard) and keeps its stronger words, No on the keyboard, for any other folder on the drive Windows runs from")
    check("function FilesFolderProblem" in iss and iss.count("FilesFolderProblem(FilesDir)") == 2 and "(CurPageID = FilesPage.ID) and (not WizardSilent)" in iss,
          "MUST-FAIL: ONE test of the chosen folder, used by the page AND by the install step (so /FILESDIR= is checked too)")
    for words in ("Choose a folder for your films and work files.", "Choose a folder on a drive inside this computer", "That drive is not a disk inside this computer", "A folder name cannot hold any of these letters",
                  "A folder name cannot use .. in it", "That folder name is too long", "Choose a folder that is not inside the Ryagram program folder", "already has files in it that are not Ryagram"):
        check(words in iss, f"a refusal in plain words: {words!r}")
    check("the drive Windows runs from" in iss and "MB_YESNO or MB_DEFBUTTON2) = IDNO" in iss and "SameText(ExtractFileDrive(FilesDir), ExpandConstant('{sd}'))" in iss,
          "a folder on C: is allowed with a plain warning and a way out (No goes back to choose another drive; the default answer is No)")
    check("function JsonQuote" in iss and "(C < 32) or (C > 126)" in iss and "'\\u' + HexLetter" in iss and "Result := Result + '\\\\'" in iss and "'\\\"'" in iss,
          "the folder name is written to the settings file as plain ASCII JSON: a backslash and a quote escaped, every other letter outside the plain range as \\uXXXX (any name survives, on any code page)")
    check(f'"schema":"{dm.SETTINGS_SCHEMA}"' in iss and mai.SETTINGS_SCHEMA == dm.SETTINGS_SCHEMA and mai.SETTINGS_NAME == dm.SETTINGS_NAME == mab.SETTINGS_NAME and f"{{app}}\\{dm.SETTINGS_NAME}" in iss,
          "the setup and the app agree on the settings file's name and schema (one string each side, checked equal)")
    check(mai.FILES_FOLDER_MAX == dm.FOLDER_MAX_CHARS and f"Length(Dir) > {mai.FILES_FOLDER_MAX}" in iss, "the setup's longest films-folder name is the same number the app refuses above")
    longest = mai.longest_relative_path(b)
    check(f"Length(Dir) > {mai.max_app_chars(b)}" in iss and mai.max_app_chars(b) == mai.PATH_LIMIT - 10 - (longest + 1) and mai.max_app_chars(b) > 40,
          f"the program folder's longest name is worked out from THIS bundle's longest file path ({longest} letters), so no program file can pass Windows' 259")
    check("FilesPage" in iss and ('films":"' in iss) and "RaiseException('Setup could not save where your films should go.')" in iss, "if the answer cannot be saved the setup stops with a sentence, not half done")
    check(iss.count("RYAGRAM-FILES-FOLDER.txt") >= 2 and "SaveStringsToUTF8File" in iss and "LoadStringsFromFile(App + '\\" + mai.POINTER_NAME in iss and "FilesAtUninstall := RecordedFilesFolder(App)" in iss and "function InitializeUninstall" in iss,
          "the uninstaller finds the films folder from a one-line UTF-8 note the setup wrote (read before anything is removed), not by parsing the settings file")
    check(f"Name: \"{{app}}\\{dm.SETTINGS_NAME}\"" in iss and f"Name: \"{{app}}\\{mai.POINTER_NAME}\"" in iss, "the uninstaller removes both small files it added")
    check("UpdateReadyMemo" in iss and "Your films and work files:" in iss, "the 'Ready to install' page lists the films folder")
    bat_text = (b / "Open Ryagram.bat").read_text(encoding="ascii")
    check(f'--settings "%~dp0{dm.SETTINGS_NAME}"' in bat_text and "films" not in bat_text.replace('"%~dp0films"', "") and "setlocal DisableDelayedExpansion" in bat_text,
          "the start file passes only the NAME of the settings file inside the program folder, never the person's folder, and turns delayed expansion off")
    check("INTERNAL" not in (b / "START-HERE.txt").read_text(encoding="ascii") and "unzip" not in (b / "START-HERE.txt").read_text(encoding="ascii").lower() and "signature" not in (b / "START-HERE.txt").read_text(encoding="ascii").lower()
          and "we know of" not in (b / "START-HERE.txt").read_text(encoding="ascii"), "the START-HERE for a setup says nothing about unzipping, a signature or what 'we know of'")

    print("\nrefusals (each must leave --out absent or untouched)")
    cases = []

    def refuse(what, word, **kw):
        nm = "r%d" % len(cases)
        cases.append(nm)
        info, err, o = attempt(root, nm, **kw)
        check(info is None and err and word in err and (not o.exists() or o.name == "full" or not any(o.iterdir())), f"MUST-FAIL: {what}: refused ({(err or 'NOT REFUSED')[:80]!r}) and nothing is left in the output folder")

    b2 = make_bundle(fresh("w2"))
    (b2 / "tools" / "desktop_maker.py").write_text("print('changed')\n")
    refuse("a bundle that fails its own start-time check", "start-time check", bundle=b2, iscc=stub)
    b3 = make_bundle(fresh("w3"))
    (b3 / "SHA256SUMS.txt").unlink()
    refuse("a folder that is not a bundle", "not a bundle", bundle=b3, iscc=stub)
    b4 = make_bundle(fresh("w4"))
    tok = "rgn_" + "A" * 43
    (b4 / "tools" / "desktop_maker.py").write_text("# chosen_folders\nt = '" + tok + "'\n")
    sums = (b4 / "SHA256SUMS.txt").read_text()
    lines = []
    for l in sums.splitlines():
        h, rel = l[:64], l[66:]
        lines.append(f"{sha(b4 / rel)}  {rel}" if rel != "BUNDLE-MANIFEST.json" else l)
    (b4 / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    refuse("a bundle that holds a node token (its checksums are fine, so only the leak scan can see it)", "must never travel", bundle=b4, iscc=stub)
    b5 = make_bundle(fresh("w5"))
    old_bat = (b5 / "Open Ryagram.bat").read_bytes().replace(b' --settings "%~dp0RYAGRAM-SETTINGS.json"', b"")           # a start file built before 11-28: it would send the films to {app}\films, not where the person chose
    (b5 / "Open Ryagram.bat").write_bytes(old_bat)
    lines = []
    for l in (b5 / "SHA256SUMS.txt").read_text().splitlines():
        h, rel = l[:64], l[66:]
        lines.append(f"{sha(b5 / rel)}  {rel}" if rel not in ("BUNDLE-MANIFEST.json",) else l)
    (b5 / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    assert vb.check(b5) == [], vb.check(b5)
    refuse("MUST-FAIL (11-28): a bundle whose start file does not read the folder settings (the films would go where the person did not choose)", "does not read the folder settings", bundle=b5, iscc=stub)
    refuse("a version label with odd characters", "version label", bundle=b, iscc=stub, version="7 && del")
    refuse("an empty version label", "version label", bundle=b, iscc=stub, version="")
    refuse("a missing compiler", "was not found", bundle=b, iscc=root / "nope.exe")
    refuse("a compiler that is not signed", "not signed by", bundle=b, iscc=stub, sig=NO_SIG)
    refuse("a compiler signed by someone else", "not signed by", bundle=b, iscc=stub, sig=FAKE_SIG)
    refuse("MUST-FAIL (CC1 LOW-A): the RIGHT name with the WRONG certificate thumbprint", "pinned certificate", bundle=b, iscc=stub, sig=WRONG_THUMB)
    refuse("MUST-FAIL (CC1 LOW-A): a look-alike subject that merely CONTAINS the name (CN=NotPyrsys B.V. Ltd)", "pinned certificate", bundle=b, iscc=stub, sig=LOOKALIKE)
    refuse("MUST-FAIL (CC1 LOW-A): a compiler file that is not the pinned one, even with a perfect signature answer", "not the compiler that was verified", bundle=b, iscc=stub, pins={"0" * 64: {"thumbprint": THUMB}})
    check(mai.COMPILER_PINS.get("0a8757031b33777e4c9cbffee40f11a5062b36d25cbe144c1db73b6102b80ad7", {}).get("thumbprint") == "E0AB19C8D38CBF9C44709925122A7A02F8C70CB7" and len(mai.COMPILER_PINS) == 1,
          "the shipped pin is the one compiler file CC1 and I both read (SHA-256 0a875703..., thumbprint E0AB19C8...)")
    refuse("a compiler whose signature no longer matches the file", "not signed by", bundle=b, iscc=stub, sig=BAD_SIG)
    refuse("a compile that fails", "did not finish", bundle=b, iscc=make_stub(root, rc=1))
    refuse("a compile that says fine but writes no setup file", "did not finish", bundle=b, iscc=make_stub(root, rc=0, write=False))
    full = root / "full"
    full.mkdir()
    (full / "x").write_text("x")
    refuse("an output folder that already has files", "not empty", bundle=b, iscc=stub, out=full)
    ghost = next(L for L in "ZYXWVUTSRQPONMLKJIHGFE" if not os.path.exists(f"{L}:\\"))          # a drive letter this PC does not have: even a broken guard cannot create anything there
    ghost_out = Path(f"{ghost}:/Ryagram-installer-check-not-created")
    info, err, o = attempt(root, "offd", bundle=b, iscc=stub, out=ghost_out, allow_any_drive=False)
    check(info is None and err and "D:" in err and not ghost_out.exists(), f"MUST-FAIL: an output folder off D: is refused and not created (aimed at the missing drive {ghost}:, never at a real root)")
    keep = mai.need_free
    mai.need_free = lambda bundle: 1 << 60
    refuse("too little free space", "free space", bundle=b, iscc=stub)
    mai.need_free = keep
    check(sha(b / "tools" / "verify_bundle.py") == before["tools/verify_bundle.py"], "the refused runs changed nothing in the good bundle")

    print("\nthe compiler's whole folder is pinned (CC1 00:21)")
    inno = fresh("inno-folder")
    (inno / "Languages").mkdir()
    (inno / "ISCmplr.dll").write_bytes(b"dll-1")
    (inno / "ISPP.dll").write_bytes(b"dll-2")
    (inno / "Languages" / "German.isl").write_text("de")
    shutil.copy2(stub, inno / "iscc.bat")
    good = {"ISCmplr.dll": sha(inno / "ISCmplr.dll"), "ISPP.dll": sha(inno / "ISPP.dll"), "Languages/German.isl": sha(inno / "Languages" / "German.isl"), "iscc.bat": sha(inno / "iscc.bat")}
    def folder_try(name, listing):
        i, e, o = attempt(root, name, bundle=b, iscc=inno / "iscc.bat", check_folder=True, folder_pins=listing)
        return i, e
    i, e = folder_try("fo1", good)
    check(i is not None and e is None, f"a compiler folder that is exactly the verified list is accepted ({e})")
    (inno / "unins000.dat").write_bytes(b"differs per install")
    i, e = folder_try("fo2", good)
    check(i is not None, "and the uninstall record unins000.* may be there and differ")
    for evil in ("unins_evil.dll", "uninst.dll", "unins000.dll", "unins0001.exe"):
        (inno / evil).write_bytes(b"x")
        i, e = folder_try("fo3x", good)
        check(i is None and e and f"{evil} was added" in e, f"MUST-FAIL (CC1 00:25): an extra file named {evil} is NOT mistaken for the uninstall record ({(e or 'NOT REFUSED')[:60]!r})")
        (inno / evil).unlink()
    (inno / "ISPP.dll").write_bytes(b"dll-2-CHANGED")
    i, e = folder_try("fo3", good)
    check(i is None and e and "ISPP.dll has been changed" in e, f"MUST-FAIL: a changed DLL beside the compiler refuses it ({(e or 'NOT REFUSED')[:80]!r})")
    (inno / "ISPP.dll").write_bytes(b"dll-2")
    (inno / "Evil.dll").write_bytes(b"x")
    i, e = folder_try("fo4", good)
    check(i is None and e and "Evil.dll was added" in e, f"MUST-FAIL: an extra DLL in the compiler's folder refuses it ({(e or 'NOT REFUSED')[:80]!r})")
    (inno / "Evil.dll").unlink()
    (inno / "Languages" / "German.isl").unlink()
    i, e = folder_try("fo5", good)
    check(i is None and e and "German.isl is missing" in e, f"MUST-FAIL: a missing file refuses it ({(e or 'NOT REFUSED')[:80]!r})")
    lst = mai.load_folder_list()
    check(len(lst) > 100 and "ISCmplr.dll" in lst and all(len(h) == 64 for h in lst.values()) and not any(k.lower().startswith("unins") for k in lst), "the shipped list names every file of the verified Inno folder (ISCmplr.dll and ISPP.dll among them) and none of the uninstall record")

    print("\nthe small things CC1 listed")
    odd = fresh("odd '; echo INJECTED; '")
    f = odd / "x.bat"
    f.write_text("@echo off\r\n")
    sig = mai.run_signature_check(f)
    check("INJECTED" not in sig and sig.split("|")[0] in ("NotSigned", "UnknownError", "Valid"), f"LOW-1: a quote and a semicolon in the compiler's path do not run anything in PowerShell ({sig[:40]!r})")
    for what, name in (("braces", "w{x}"), ("an accented letter", "wé")):
        bad_root = fresh(name)
        bb = make_bundle(bad_root)
        info, err, o = attempt(bad_root, "o", bundle=bb, iscc=stub)
        check(info is None and err and "plain letters" in err, f"LOW-3: a path with {what} is refused in a sentence ({(err or 'NOT REFUSED')[:60]!r})")

    print("\nthe source")
    src = (HERE / "make_app_installer.py").read_text(encoding="utf-8")
    code = src.split('"""', 2)[2]
    check(not re.search(r"^\s*(import|from)\s+(socket|urllib|http|requests|ftplib|smtplib|ssl)\b", code, re.M), "the builder imports no networking module (it downloads nothing)")
    check("subprocess.run([str(iscc), \"/Q\", str(iss)]" in code and code.count("subprocess.run(") == 2, "it runs exactly two programs: Windows' signature check and the compiler")
    check("EXPECT_SIGNER" in code and "check_signature(iscc" in code, "the compiler's signature is checked before it is ever run")
    print()
    if FAILS:
        print("FAILED: " + "; ".join(FAILS))
        return 1
    print("all passed")
    shutil.rmtree(root, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
