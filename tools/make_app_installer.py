"""Wraps the r9 portable app folder in a Windows setup exe with Inno Setup (install option C, NEXT-CONNECT 108). Standard library only. NOTHING IS DOWNLOADED by this script: Inno Setup's
compiler (ISCC.exe) must already be on this PC (a Ryan-approved download, kept on D:), and the input is a bundle folder built by tools/make_app_bundle.py.

    python tools/make_app_installer.py --bundle D:/Ryagram-bundles/app-N --iscc "D:/Ryagram-tools/InnoSetup/ISCC.exe" --out D:/Ryagram-installers/setup-N --version N

THE SETUP EXE: per-user (no administrator prompt); installs the program into a NEW folder under the person's own user folder (%LOCALAPPDATA%\\Programs\\Ryagram, then Ryagram 2, 3 ... when a name already holds files), or into the folder of its own earlier install (Inno's uninstall record for this AppId), never into a drive folder such as D:\\Ryagram (the person can choose another folder, and a folder that holds files is refused unless that record says an earlier Ryagram setup made it); ONE EXTRA PAGE
asks where the films and the work files go (CONNECT 11-28, RENDERER's item 1): a folder on a disk inside this computer, by default Ryagram files inside the person's own Videos folder (and only when the drive that would hold it has under about 10 GB free, the fixed disk with the most free room; never a USB stick, a card, a disc drive or a network drive); a plain warning when the choice is on C:, and a Browse button to choose another folder or drive. The choice is written to RYAGRAM-SETTINGS.json inside the program folder, in plain ASCII (non-ASCII
letters as \\uXXXX), and the APP reads it itself (tools/desktop_maker.py chosen_folders): no folder name ever goes through the start file or a command line. A Start menu entry "Ryagram" (it runs Open Ryagram.bat,
minimized) and, on the last page, a ticked "Open Ryagram now" box for the first start; an uninstaller in Windows' Apps list. No auto-start, no service, no file association, no registry entry beyond Inno's own
uninstall record. The program files are the bundle's, unchanged, so the start-time self-check (tools/verify_bundle.py) works in the installed folder exactly as in the zip. The uninstaller asks two questions, in plain words,
whether to delete the films, and whether to delete the work files and the downloaded listening model (the films default to being kept); what the person does not delete stays and everything else goes, and a last message says which. A newer setup (same AppId) upgrades in place and keeps the films.
Ryagram never updates itself and never fetches program code.

IT REFUSES, and leaves nothing behind in --out, when: the bundle is missing its manifest or its own start-time self-check fails (a damaged bundle is never wrapped); the bundle's start file does not read the
folder settings (a bundle built before 11-28 would put the films where the person did not choose); the leak scan finds anything that must never travel; --out is not on D: (the storage rule) or is not empty;
ISCC.exe is missing, is not named ISCC.exe, or is not signed by the expected publisher (Windows' own check, run through PowerShell); the version label has odd characters; there is too little free space; the
compile fails. It prints the setup file's exact name, size and SHA-256 for Ryan to read to Sam, and writes SETUP-MANIFEST.json beside it (setup hash, the bundle's manifest hash, the app head, downloads_made 0).
The setup exe is NOT code-signed (a money decision, later): Windows will say Unknown publisher.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import verify_bundle  # noqa: E402
from make_app_bundle import leak_scan  # noqa: E402

APP_ID = "635FB146-7DBF-4396-BC2B-20E4C5154435"          # fixed: a newer setup upgrades the older install in place
EXPECT_SIGNER = "Pyrsys B.V."                         # READ from the real Inno Setup 6.7.3 (ISCC.exe and the installer both: Windows says Valid, signer CN=Pyrsys B.V., O=Pyrsys B.V., NL; Pyrsys is the maintainer's company); a compiler signed by anyone else is refused
# CC1 00:18 LOW-A: the compiler is pinned by the exact file and its certificate, not by a name. Read from the real Inno Setup 6.7.3 on 2026-10-21 (CC1 read the same values).
COMPILER_PINS = {
    "0a8757031b33777e4c9cbffee40f11a5062b36d25cbe144c1db73b6102b80ad7": {"thumbprint": "E0AB19C8D38CBF9C44709925122A7A02F8C70CB7", "what": "Inno Setup 6.7.3 ISCC.exe"},
}
FOLDER_LIST = HERE / "inno-6.7.3-files.sha256"          # SHA-256 of every file of the verified Inno Setup 6.7.3 folder (not the uninstall record unins000.*, which differs per install)
UNINS_RECORD = re.compile(r"^unins\d{3}\.(dat|exe|msg)$")       # only the real uninstall record may differ; 'uninst.dll' or 'unins_evil.dll' are NOT it (CC1 00:25)
SAFE_PATH = re.compile(r"^[A-Za-z0-9 _.()\\/:-]+$")
VERSION_OK = re.compile(r"^[A-Za-z0-9._-]{1,20}$")
SETTINGS_NAME = "RYAGRAM-SETTINGS.json"                 # the file the setup writes and the app reads (tools/desktop_maker.py SETTINGS_NAME; check-app-folders.py proves the two agree)
SETTINGS_SCHEMA = "ryagram.app-folders/0"
POINTER_NAME = "RYAGRAM-FILES-FOLDER.txt"               # one line, UTF-8: the folder the uninstaller asks about (it never parses the settings file)
FILES_FOLDER_MAX = 120                                  # letters in the films-and-work folder's full name; the app refuses more (desktop_maker.FOLDER_MAX_CHARS)
PATH_LIMIT = 259                                        # Windows' longest ordinary path
ICON_NAME = "Ryagram.ico"                               # walk 5 finding A1b (CONNECT 12-04): the setup's own icon, the Start menu shortcut's and the Apps list entry's. The site's icon file, byte for byte (favicon.ico at the root of this checkout), copied beside the script and installed next to the program; it is NOT part of the bundle (so the bundle's file list and checks do not change)
ICON_SOURCE = HERE.parent / "brand" / "Ryagram.ico"                  # the ONE place the logo lives (brand/README.txt); until a logo is dropped it is the site icon byte for byte
try:
    ICON_SHA256 = json.loads((HERE.parent / "brand" / "PINS.json").read_text(encoding="utf-8"))["ico_sha256"]      # the pin moves with a deliberate swap (tools/brand_swap.py --apply), never silently
except (OSError, ValueError, KeyError):
    ICON_SHA256 = ""                                                   # no pin: every build is refused (the check below never matches an empty pin)
DISPLAY_VERSION = "0.1 Beta"                              # what Windows' list of installed apps shows (the file name keeps the build label, for example 1129s)

ISS = r'''; Written by tools/make_app_installer.py. Do not edit by hand: the next build overwrites it.
[Setup]
AppId={{__APP_ID__}
AppName=Ryagram
AppVersion=__DISPLAY_VERSION__
AppPublisher=Ryagram
DefaultDirName={code:DefaultFolder}
DisableDirPage=no
DirExistsWarning=no
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=__OUT_DIR__
OutputBaseFilename=__BASENAME__
Compression=lzma2/normal
SolidCompression=no
UninstallDisplayName=Ryagram
SetupIconFile=__OUT_DIR__\__ICON__
UninstallDisplayIcon={app}\__ICON__
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=no
RestartApplications=no
SetupLogging=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Messages]
FinishedLabel=Ryagram is on this computer. Open it from the Start menu.%n%nThe first time it opens, it shows a short code. Approve the code on uselai.com while you are signed in there. No password is typed into Ryagram.%n%nA small black window (it looks like a Command Prompt) stays open while Ryagram runs. Close it to stop Ryagram.%n%nThe first time, Ryagram asks you to download its listening model (about 464 MB). It is saved in the Ryagram program folder, in the folder called models, not in Downloads.%n%nRyagram never updates itself. To update it, run a newer Ryagram setup file: your films and work files are kept.
ConfirmUninstall=Remove %1 from this computer?%n%nWhat happens to your films, work files and listening model is the choice you just made.

[Dirs]
Name: "{app}\models"
Name: "{code:FilesFolder}\films"; Flags: uninsneveruninstall
Name: "{code:FilesFolder}\work"; Flags: uninsneveruninstall

[Files]
Source: "__BUNDLE__\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "__OUT_DIR__\__ICON__"; DestDir: "{app}"; Flags: ignoreversion
Source: "__OUT_DIR__\RYAGRAM-FOLDER.txt"; DestDir: "{code:FilesFolder}\films"; Flags: uninsneveruninstall
Source: "__OUT_DIR__\RYAGRAM-FOLDER.txt"; DestDir: "{code:FilesFolder}\work"; Flags: uninsneveruninstall
Source: "__OUT_DIR__\RYAGRAM-FOLDER.txt"; DestDir: "{app}\models"; Flags: uninsneveruninstall

[UninstallDelete]
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\ffmpeg"
Type: filesandordirs; Name: "{app}\ryagram"
Type: filesandordirs; Name: "{app}\tools"
Type: filesandordirs; Name: "{app}\recipes"
Type: filesandordirs; Name: "{app}\docs"
Type: files; Name: "{app}\__SETTINGS__"
Type: files; Name: "{app}\__POINTER__"

[Icons]
Name: "{autoprograms}\Ryagram"; Filename: "{app}\Open Ryagram.bat"; WorkingDir: "{app}"; Comment: "Open Ryagram"; IconFilename: "{app}\__ICON__"; Flags: runminimized

[Run]
Filename: "{app}\Open Ryagram.bat"; WorkingDir: "{app}"; Description: "Open Ryagram now"; Flags: postinstall nowait skipifsilent shellexec runminimized

[Code]
function GetDriveType(RootPath: String): Cardinal;
  external 'GetDriveTypeW@kernel32.dll stdcall';

var
  FilesPage: TInputDirWizardPage;
  FilesAtUninstall: String;
  AskedDelFilms, AskedDelWork, AskedUnattended: Boolean;                  { the choice made in InitializeUninstall, before anything is removed }

{ a plain folder on a disk inside this computer (a drive letter, a fixed disk): not a network name, not a USB stick or a card, not a disc drive }
function IsLocalFixedPath(Dir: String): Boolean;
begin
  Result := (Length(Dir) >= 3) and (Dir[2] = ':') and (Dir[3] = '\') and (((Dir[1] >= 'A') and (Dir[1] <= 'Z')) or ((Dir[1] >= 'a') and (Dir[1] <= 'z'))) and (GetDriveType(Copy(Dir, 1, 3)) = 3);
end;

{ the person's own Videos folder, where Windows keeps it for this person (it may have been moved); when that is not a plain folder on a disk inside this computer, Videos in the user folder }
function VideosFolder: String;
begin
  Result := RemoveBackslashUnlessRoot(Trim(GetShellFolderByCSIDL($000E, False)));         { CSIDL_MYVIDEO }
  if not IsLocalFixedPath(Result) then
  begin
    Result := ExpandConstant('{%USERPROFILE|}');
    if Result = '' then
      Result := ExpandConstant('{localappdata}')
    else
      Result := Result + '\Videos';
  end;
end;

{ where the films and the work files go when the person has not chosen (Ryan 11-30): a folder called Ryagram files inside the person's own Videos folder. ONLY when the drive that would hold it has under about 10 GB free: the fixed disk inside this computer with the MOST free room (never a USB stick, a card, a disc drive or a network drive), and only if it has more than that }
function DefaultFilesFolder: String;
var
  L: Integer;
  Root, Best: String;
  Free, Total, BestFree: Int64;
begin
  Result := VideosFolder + '\Ryagram files';
  if IsLocalFixedPath(Result) and GetSpaceOnDisk64(Copy(Result, 1, 3), Free, Total) and (Free < 10000000000) then
  begin
    Best := '';
    BestFree := 10000000000;
    for L := Ord('C') to Ord('Z') do
    begin
      Root := Chr(L) + ':\';
      if (GetDriveType(Root) = 3) and GetSpaceOnDisk64(Root, Free, Total) and (Free > BestFree) then
      begin
        Best := Root;
        BestFree := Free;
      end;
    end;
    if Best <> '' then
      Result := Best + 'Ryagram files';
  end;
end;

{ the folder for the films and the work files: the page when there is one, else /FILESDIR=, else the default }
function FilesDir: String;
begin
  if FilesPage <> nil then
    Result := FilesPage.Values[0]
  else if ExpandConstant('{param:FILESDIR|}') <> '' then
    Result := ExpandConstant('{param:FILESDIR|}')
  else
    Result := DefaultFilesFolder;
  Result := RemoveBackslashUnlessRoot(Trim(Result));
end;

function FilesFolder(Param: String): String;
begin
  Result := RemoveBackslash(FilesDir);                              { no closing backslash even for a drive root: the script adds \films and \work }
end;

{ films or work folders from an earlier run (Ryagram's own marker inside) are in this folder: they are used again and kept }
function FilesFolderReused(Dir: String): Boolean;
begin
  Result := FileExists(AddBackslash(Dir) + 'films\RYAGRAM-FOLDER.txt') or FileExists(AddBackslash(Dir) + 'work\RYAGRAM-FOLDER.txt');
end;

procedure InitializeWizard;
var
  Start: String;
begin
  Start := ExpandConstant('{param:FILESDIR|}');
  if Start = '' then
    Start := GetPreviousData('FilesFolder', DefaultFilesFolder);
  FilesPage := CreateInputDirPage(wpSelectDir, 'Where should your films go?', 'Your films and the files used to make them are kept in this folder.',
    'Ryagram will make two folders inside the folder below: one called films and one called work. Films and work files can take a lot of room, so choose a drive with plenty of free space. To choose another folder or another drive, press Browse.', False, '');
  FilesPage.Add('');
  FilesPage.Values[0] := Start;
end;

procedure RegisterPreviousData(PreviousDataKey: Integer);
begin
  SetPreviousData(PreviousDataKey, 'FilesFolder', FilesDir);
end;

function UpdateReadyMemo(Space, NewLine, MemoUserInfoInfo, MemoDirInfo, MemoTypeInfo, MemoComponentsInfo, MemoGroupInfo, MemoTasksInfo: String): String;
begin
  Result := MemoDirInfo + NewLine + NewLine + 'Your films and work files:' + NewLine + Space + FilesDir;
  if FilesFolderReused(FilesDir) then
    Result := Result + NewLine + Space + '(films and work files from an earlier Ryagram are in it: they are used again and kept)';
end;

function IsKeptFolder(Dir, Name: String): Boolean;
begin
  Result := (SameText(Name, 'films') or SameText(Name, 'work') or SameText(Name, 'models')) and FileExists(Dir + '\' + Name + '\RYAGRAM-FOLDER.txt');
end;

function FolderHasFiles(Dir: String): Boolean;
var
  FindRec: TFindRec;
begin
  Result := False;
  if FindFirst(Dir + '\*', FindRec) then
  begin
    try
      repeat
        { films, work and models are common names: one counts as Ryagram's own only when it carries Ryagram's marker file (written by an earlier setup, kept by an uninstall that kept the files) }
        if (FindRec.Name <> '.') and (FindRec.Name <> '..') and (not IsKeptFolder(Dir, FindRec.Name)) then
          Result := True;
      until Result or (not FindNext(FindRec));
    finally
      FindClose(FindRec);
    end;
  end;
end;

{ the record Inno itself keeps of an earlier install of THIS app (its own uninstall entry for the same AppId): the only thing that makes a folder 'an earlier Ryagram'. A file name in a folder proves nothing }
function EarlierInstallFolder: String;
begin
  Result := '';
  if not RegQueryStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{__APP_GUID__}_is1', 'Inno Setup: App Path', Result) then
    Result := '';
  Result := RemoveBackslashUnlessRoot(Trim(Result));
end;

function IsEarlierInstall(Dir: String): Boolean;
var
  Earlier: String;
begin
  Earlier := EarlierInstallFolder;
  Result := (Earlier <> '') and SameText(Earlier, RemoveBackslashUnlessRoot(Dir));
end;

{ the program folder offered first: this app's own earlier folder when there is one (an upgrade goes in place), else a NEW folder under the person's own user folder; a name already taken by someone's files is skipped, so the offer never collides with anything on the computer }
function DefaultFolder(Param: String): String;
var
  Base: String;
  N: Integer;
begin
  Result := EarlierInstallFolder;
  if Result = '' then
  begin
    Base := ExpandConstant('{localappdata}\Programs\Ryagram');
    Result := Base;
    N := 1;
    while DirExists(Result) and FolderHasFiles(Result) and (N < 50) do
    begin
      N := N + 1;
      Result := Base + ' ' + IntToStr(N);
    end;
  end;
end;

{ HIGH-1 (a): a folder that already holds someone's files is refused, unless Inno's own record says it is where an earlier Ryagram setup put this app (an upgrade). One test, used by the folder page AND by the install step, so a folder given on the command line (/DIR=) is checked too }
function FolderProblem(Dir: String): String;
begin
  Result := '';
  if Length(Dir) > __MAX_APP_CHARS__ then
    Result := 'That folder name is too long for the Ryagram program (the most is __MAX_APP_CHARS__ letters). Choose a shorter one, closer to the top of the drive.'
  else if DirExists(Dir) and FolderHasFiles(Dir) and (not IsEarlierInstall(Dir)) then
    Result := 'That folder already has files in it and was not made by an earlier Ryagram setup. Choose a new or empty folder, so none of your files are touched.';
end;

function HasBadLetter(S: String): Boolean;
var
  I: Integer;
begin
  Result := False;
  for I := 4 to Length(S) do
    if (Ord(S[I]) < 32) or (Pos(Copy(S, I, 1), '<>"|?*:') > 0) then
      Result := True;
end;

function IsInside(Dir, Parent: String): Boolean;
begin
  Result := SameText(Dir, Parent) or SameText(Copy(Dir, 1, Length(Parent) + 1), Parent + '\');
end;

function OwnSubfolderProblem(Dir, Name: String): String;
begin
  Result := '';
  if DirExists(AddBackslash(Dir) + Name) and (not FileExists(AddBackslash(Dir) + Name + '\RYAGRAM-FOLDER.txt')) and FolderHasFiles(AddBackslash(Dir) + Name) then
    Result := 'The folder ' + Name + ' inside that folder already has files in it that are not Ryagram''s. Choose a new or empty folder, so none of your files are touched.';
end;

{ the folder for the films and work files: one test, used by the page and by the install step (so /FILESDIR= is checked too) }
function FilesFolderProblem(Dir: String): String;
begin
  Result := '';
  if Dir = '' then
    Result := 'Choose a folder for your films and work files.'
  else if not ((Length(Dir) >= 3) and (Dir[2] = ':') and (Dir[3] = '\') and (((Dir[1] >= 'A') and (Dir[1] <= 'Z')) or ((Dir[1] >= 'a') and (Dir[1] <= 'z')))) then
    Result := 'Choose a folder on a drive inside this computer, for example D:\Ryagram files.'
  else if GetDriveType(Copy(Dir, 1, 3)) <> 3 then
    Result := 'That drive is not a disk inside this computer (it may be a USB stick, a card or a network drive). Choose a folder on a disk inside this computer.'
  else if HasBadLetter(Dir) then
    Result := 'A folder name cannot hold any of these letters: < > " | ? * :'
  else if Pos('\..\', Dir + '\') > 0 then
    Result := 'A folder name cannot use .. in it. Choose a plain folder.'
  else if Length(Dir) > __MAX_FILES_CHARS__ then
    Result := 'That folder name is too long (' + IntToStr(Length(Dir)) + ' letters; the most is __MAX_FILES_CHARS__). Choose a shorter one, closer to the top of the drive.'
  else if IsInside(Dir, RemoveBackslashUnlessRoot(WizardDirValue)) then
    Result := 'Choose a folder that is not inside the Ryagram program folder: that folder is removed when Ryagram is uninstalled.'
  else
  begin
    Result := OwnSubfolderProblem(Dir, 'films');
    if Result = '' then
      Result := OwnSubfolderProblem(Dir, 'work');
  end;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Problem: String;
begin
  Result := True;
  if (CurPageID = wpSelectDir) and (not WizardSilent) then          { an unattended install is checked in PrepareToInstall; an error message box would wait for a person }
  begin
    Problem := FolderProblem(RemoveBackslashUnlessRoot(WizardDirValue));
    if Problem <> '' then
    begin
      MsgBox(Problem, mbError, MB_OK);
      Result := False;
    end;
  end;
  if (CurPageID = FilesPage.ID) and (not WizardSilent) then
  begin
    Problem := FilesFolderProblem(FilesDir);
    if Problem <> '' then
    begin
      MsgBox(Problem, mbError, MB_OK);
      Result := False;
    end
    else if SameText(ExtractFileDrive(FilesDir), ExpandConstant('{sd}')) then
    begin
      { allowed, with a plain warning and a way out (below) }
      if IsInside(FilesDir, VideosFolder) then
      begin
        { the Videos default: a plain note, and Yes is the answer on the keyboard }
        if MsgBox('Your films and work files will go in your Videos folder:' + #13#10 + FilesDir + #13#10 + #13#10 + 'Films can take a lot of room, so now and then check how much free space this drive has.' + #13#10 + #13#10 + 'Use this folder? Choose No to pick a folder on another drive.', mbConfirmation, MB_YESNO) = IDNO then
          Result := False;
      end
      else if MsgBox('This folder is on the ' + ExtractFileDrive(FilesDir) + ' drive, the drive Windows runs from. Films and work files can take a lot of room, and a full ' + ExtractFileDrive(FilesDir) + ' drive can make Windows slow or stop it working well.' + #13#10 + #13#10 + 'Keep this folder? Choose No to pick a folder on another drive.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDNO then
        Result := False;
    end;
  end;
  if Result and (CurPageID = FilesPage.ID) and (not WizardSilent) then
    if FilesFolderReused(FilesDir) and (not SameText(FilesDir, GetPreviousData('FilesFolder', ''))) then
      if MsgBox('This folder already has films or work files from an earlier Ryagram. They will be used again and kept as they are.' + #13#10 + #13#10 + 'Use this folder? Choose No to pick another folder.', mbConfirmation, MB_YESNO) = IDNO then
        Result := False;
end;

{ True when a program started from inside this folder is running: Ryagram's small black window runs python.exe and ffmpeg.exe from here. The uninstaller's own files are not counted. A PowerShell that cannot start counts as 'not running' (the person is then no worse off than before this check). }
function RyagramRunningIn(Dir: String): Boolean;
var
  P, Cmd: String;
  Code: Integer;
begin
  Result := False;
  if Trim(Dir) = '' then
    Exit;
  P := AddBackslash(RemoveBackslashUnlessRoot(Dir));
  StringChangeEx(P, Chr(39), Chr(39) + Chr(39), True);                              { a quote in a folder name is doubled inside a PowerShell string }
  Cmd := '-NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "$p = ' + Chr(39) + P + Chr(39) + '; $n = @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.StartsWith($p, [StringComparison]::OrdinalIgnoreCase) -and ($_.Name -notlike ' + Chr(39) + 'unins*' + Chr(39) + ') }).Count; if ($n -gt 0) { exit 1 } else { exit 0 }"';
  if Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'), Cmd, '', SW_HIDE, ewWaitUntilTerminated, Code) then
    Result := (Code = 1);
end;

{ Ask the person to close Ryagram, and look again each time they press OK. True = go on (it is closed), False = Cancel: stop with nothing touched. Ryagram is never closed for them (a film could be half built). }
function CloseRyagramFirst(Dir, Action: String): Boolean;
begin
  Result := True;
  while RyagramRunningIn(Dir) do
    if MsgBox('Ryagram is open right now. Close its small black window (it looks like a Command Prompt) so that Ryagram can be ' + Action + ', then press OK.' + #13#10 + #13#10 + 'Press Cancel to stop and leave everything as it is.', mbConfirmation, MB_OKCANCEL) = IDCANCEL then
    begin
      Result := False;
      Exit;
    end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := FolderProblem(RemoveBackslashUnlessRoot(WizardDirValue));
  if Result = '' then
    Result := FilesFolderProblem(FilesDir);
  if (Result = '') and RyagramRunningIn(WizardDirValue) then
  begin
    if WizardSilent then
    begin
      Log('Ryagram is running from this folder: close it, then run setup again. Nothing was changed.');      { an unattended install has nobody to ask }
      Abort;
    end;
    if not CloseRyagramFirst(WizardDirValue, 'updated') then
      Result := 'Ryagram is still open. Close its small black window, then press Next to try again. Nothing was changed.';
  end;
  if (Result <> '') and WizardSilent then
  begin
    Log(Result);                      { an unattended install has nobody to read a message box: it writes the reason to the log and stops, touching nothing }
    Abort;
  end;
end;

function HexLetter(N: Integer): String;
begin
  Result := Copy('0123456789abcdef', N + 1, 1);
end;

{ a folder name as JSON text, in plain ASCII: a backslash and a quote are escaped, every other letter outside the plain range is written as \uXXXX (so any name survives, whatever this computer's code page is) }
function JsonQuote(S: String): String;
var
  I, C: Integer;
begin
  Result := '';
  for I := 1 to Length(S) do
  begin
    C := Ord(S[I]);
    if C = 92 then
      Result := Result + '\\'
    else if C = 34 then
      Result := Result + '\"'
    else if (C < 32) or (C > 126) then
      Result := Result + '\u' + HexLetter((C shr 12) and 15) + HexLetter((C shr 8) and 15) + HexLetter((C shr 4) and 15) + HexLetter(C and 15)
    else
      Result := Result + S[I];
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Dir, Json: String;
  Lines: TArrayOfString;
begin
  if CurStep = ssPostInstall then
  begin
    Dir := FilesDir;
    Json := '{"schema":"__SCHEMA__","films":"' + JsonQuote(AddBackslash(Dir) + 'films') + '","work":"' + JsonQuote(AddBackslash(Dir) + 'work') + '"}' + #13#10;
    if not SaveStringToFile(ExpandConstant('{app}\__SETTINGS__'), Json, False) then
      RaiseException('Setup could not save where your films should go.');
    SetArrayLength(Lines, 1);
    Lines[0] := Dir;
    if not SaveStringsToUTF8File(ExpandConstant('{app}\__POINTER__'), Lines, False) then
      RaiseException('Setup could not save where your films should go.');
  end;
end;

{ a folder is deleted only when Ryagram's own marker is inside it, never just because of its name }
procedure DeleteIfOurs(Base, Name: String);
begin
  if FileExists(AddBackslash(Base) + Name + '\RYAGRAM-FOLDER.txt') then
    DelTree(AddBackslash(Base) + Name, True, True, True);
end;

{ the folder the setup recorded for the films and work files; believed only when it is a plain full folder name on a drive }
function RecordedFilesFolder(App: String): String;
var
  Lines: TArrayOfString;
begin
  Result := '';
  if LoadStringsFromFile(App + '\__POINTER__', Lines) and (GetArrayLength(Lines) > 0) then
    Result := Trim(Lines[0]);
  if not ((Length(Result) >= 3) and (Result[2] = ':') and (Result[3] = '\')) then
    Result := '';
end;

{ the two tick boxes of the uninstaller (Ryan 11-29): films UNticked, work files and the listening model ticked. Result: 1 = the person pressed OK (DelFilms and DelWork say what is ticked), 2 = the window was closed another way (keep everything), 0 = the form could not be made (the caller asks two plain questions instead) }
function AskDeleteBoxes(FilesFolder: String; var DelFilms, DelWork: Boolean): Integer;
var
  Form: TSetupForm;
  Head, FilmsNote, WorkNote, Foot: TNewStaticText;
  BoxFilms, BoxWork: TNewCheckBox;
  Ok, Cancel: TNewButton;
begin
  Result := 0;
  Form := CreateCustomForm(ScaleX(520), ScaleY(300), False, True);
  try
    Form.Caption := 'Remove Ryagram';
    Form.Position := poScreenCenter;
    Head := TNewStaticText.Create(Form);
    Head.Parent := Form;
    Head.Left := ScaleX(16);
    Head.Top := ScaleY(16);
    Head.Width := ScaleX(488);
    Head.AutoSize := True;
    Head.WordWrap := True;
    Head.Caption := 'Before Ryagram is removed, choose what else to delete. Press Cancel to keep everything and not remove Ryagram.';
    BoxFilms := TNewCheckBox.Create(Form);
    BoxFilms.Parent := Form;
    BoxFilms.Left := ScaleX(16);
    BoxFilms.Top := Head.Top + Head.Height + ScaleY(14);
    BoxFilms.Width := ScaleX(488);
    BoxFilms.Caption := 'Delete the films I made';
    BoxFilms.Checked := False;
    FilmsNote := TNewStaticText.Create(Form);
    FilmsNote.Parent := Form;
    FilmsNote.Left := ScaleX(36);
    FilmsNote.Top := BoxFilms.Top + BoxFilms.Height + ScaleY(2);
    FilmsNote.Width := ScaleX(468);
    FilmsNote.AutoSize := True;
    FilmsNote.WordWrap := True;
    if FilesFolder <> '' then
      FilmsNote.Caption := 'Everything in this folder is deleted: ' + AddBackslash(FilesFolder) + 'films'
    else
      FilmsNote.Caption := 'Everything in the films folder is deleted.';
    BoxWork := TNewCheckBox.Create(Form);
    BoxWork.Parent := Form;
    BoxWork.Left := ScaleX(16);
    BoxWork.Top := FilmsNote.Top + FilmsNote.Height + ScaleY(14);
    BoxWork.Width := ScaleX(488);
    BoxWork.Caption := 'Delete Ryagram''s work files and the listening model';
    BoxWork.Checked := True;
    WorkNote := TNewStaticText.Create(Form);
    WorkNote.Parent := Form;
    WorkNote.Left := ScaleX(36);
    WorkNote.Top := BoxWork.Top + BoxWork.Height + ScaleY(2);
    WorkNote.Width := ScaleX(468);
    WorkNote.AutoSize := True;
    WorkNote.WordWrap := True;
    WorkNote.Caption := 'The work files are the matching work and your saved answers. The listening model is about 464 MB and can be downloaded again.';
    Foot := TNewStaticText.Create(Form);
    Foot.Parent := Form;
    Foot.Left := ScaleX(16);
    Foot.Top := WorkNote.Top + WorkNote.Height + ScaleY(14);
    Foot.Width := ScaleX(488);
    Foot.AutoSize := True;
    Foot.WordWrap := True;
    Foot.Caption := 'Anything you leave unticked is kept.';
    Ok := TNewButton.Create(Form);
    Ok.Parent := Form;
    Ok.Caption := 'OK';
    Ok.ModalResult := mrOk;
    Ok.Width := ScaleX(88);
    Ok.Height := ScaleY(28);
    Ok.Left := ScaleX(416);
    Ok.Top := Foot.Top + Foot.Height + ScaleY(16);
    Cancel := TNewButton.Create(Form);
    Cancel.Parent := Form;
    Cancel.Caption := 'Cancel';
    Cancel.ModalResult := mrCancel;
    Cancel.Width := ScaleX(88);
    Cancel.Height := ScaleY(28);
    Cancel.Left := Ok.Left - Cancel.Width - ScaleX(8);
    Cancel.Top := Ok.Top;
    Form.ClientHeight := Ok.Top + Ok.Height + ScaleY(16);
    Form.ActiveControl := Ok;
    if Form.ShowModal = mrOk then
    begin
      DelFilms := BoxFilms.Checked;
      DelWork := BoxWork.Checked;
      Result := 1;
    end
    else
      Result := 2;                                                  { Cancel, or the window closed another way: nothing is removed }
  finally
    Form.Free;
  end;
end;

{ Before anything is removed (Ryan 11-30): the tick boxes. Cancel (or closing the window) stops the uninstall with nothing removed. If the window cannot be made, two plain questions }
function InitializeUninstall: Boolean;
var
  App, Q1, Q2, Ask: String;
  Shown: Integer;
begin
  Result := True;
  App := ExpandConstant('{app}');
  if RyagramRunningIn(App) then
  begin
    if UninstallSilent then
    begin
      Log('Ryagram is running from this folder: close it, then uninstall again. Nothing was removed.');
      Result := False;
      Exit;
    end;
    if not CloseRyagramFirst(App, 'removed') then
    begin
      Result := False;                                              { Cancel: nothing is removed }
      Exit;
    end;
  end;
  FilesAtUninstall := RecordedFilesFolder(App);                     { read before anything is removed }
  { an unattended uninstall may say /DELETEFILES=yes or /DELETEFILES=no (both at once), and a silent one with neither keeps everything }
  Ask := ExpandConstant('{param:DELETEFILES|ask}');
  AskedUnattended := (Ask = 'yes') or (Ask = 'no') or UninstallSilent;
  AskedDelFilms := (Ask = 'yes');
  AskedDelWork := (Ask = 'yes');
  if not AskedUnattended then
  begin
    AskedDelFilms := False;
    AskedDelWork := False;
    Shown := 0;
    try
      Shown := AskDeleteBoxes(FilesAtUninstall, AskedDelFilms, AskedDelWork);
    except
      Shown := 0;                                                    { the form could not be made on this computer: two plain questions instead, never a crash }
    end;
    if Shown = 2 then
      Result := False
    else if Shown = 0 then
    begin
      Q1 := 'Delete the films you made?' + #13#10 + #13#10;
      if FilesAtUninstall <> '' then
        Q1 := Q1 + 'Everything in this folder is deleted: ' + AddBackslash(FilesAtUninstall) + 'films' + #13#10 + #13#10;
      Q1 := Q1 + 'Choose No to keep them.';
      AskedDelFilms := (MsgBox(Q1, mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES);          { the answer on the keyboard is No: films are kept unless the person says Yes }
      Q2 := 'Delete Ryagram''s work files and the downloaded listening model?' + #13#10 + #13#10 + 'The work files are the matching work and your saved answers. The listening model is about 464 MB and can be downloaded again.' + #13#10 + #13#10 + 'Choose No to keep them.';
      AskedDelWork := (MsgBox(Q2, mbConfirmation, MB_YESNO) = IDYES);
    end;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  App, Last: String;
begin
  App := ExpandConstant('{app}');
  if CurUninstallStep = usPostUninstall then
  begin
    if AskedDelFilms and (FilesAtUninstall <> '') then
      DeleteIfOurs(FilesAtUninstall, 'films');
    if AskedDelWork then
    begin
      if FilesAtUninstall <> '' then
        DeleteIfOurs(FilesAtUninstall, 'work');
      DeleteIfOurs(App, 'models');
    end;
    if (FilesAtUninstall <> '') and SameText(ExtractFileName(FilesAtUninstall), 'Ryagram files') then
      RemoveDir(FilesAtUninstall);                                  { only if nothing is left in it }
    RemoveDir(App);                                                  { removes the folder only if nothing is left in it }
    if not AskedUnattended then
    begin
      Last := 'Ryagram has been removed.' + #13#10 + #13#10;
      if AskedDelFilms then
        Last := Last + 'Films: deleted.' + #13#10
      else if FilesAtUninstall <> '' then
        Last := Last + 'Films: kept, in ' + AddBackslash(FilesAtUninstall) + 'films' + #13#10
      else
        Last := Last + 'Films: kept.' + #13#10;
      if AskedDelWork then
        Last := Last + 'Work files and the listening model: deleted.'
      else
        Last := Last + 'Work files and the listening model: kept (the work files in ' + AddBackslash(FilesAtUninstall) + 'work, the model in ' + App + '\models).';
      MsgBox(Last, mbInformation, MB_OK);
    end;
  end;
end;
'''


MARKER_TEXT = ("This folder belongs to Ryagram: it holds your films, your work files or the listening model. The Ryagram setup put this note here, and the uninstaller deletes the folder\r\n"
               "only if this note is inside it and you answered Yes. Do not copy this note into a folder of your own.\r\n")


class Refused(Exception):
    pass


def longest_relative_path(bundle: Path) -> int:
    best = 0
    root = Path(bundle)
    for dirpath, _dirs, files in os.walk(root):
        for f in files:
            best = max(best, len((Path(dirpath) / f).relative_to(root).as_posix()))
    return best


def max_app_chars(bundle: Path) -> int:
    """The longest folder name the program may be put in: the bundle's longest file path must stay under Windows' 259 with 10 letters to spare."""
    return PATH_LIMIT - 10 - (longest_relative_path(bundle) + 1)


def render_iss(bundle: Path, out: Path, version: str, display_version: str = None) -> str:
    s = (ISS.replace("{{__APP_ID__}", "{{" + APP_ID + "}")
         .replace("__APP_GUID__", APP_ID)
         .replace("__DISPLAY_VERSION__", display_version or DISPLAY_VERSION)
         .replace("__VERSION__", version)
         .replace("__OUT_DIR__", str(out).replace("/", "\\"))
         .replace("__BASENAME__", f"Ryagram-Setup-{version}")
         .replace("__ICON__", ICON_NAME)
         .replace("__BUNDLE__", str(bundle).replace("/", "\\"))
         .replace("__MAX_APP_CHARS__", str(max_app_chars(bundle)))
         .replace("__MAX_FILES_CHARS__", str(FILES_FOLDER_MAX))
         .replace("__SETTINGS__", SETTINGS_NAME)
         .replace("__POINTER__", POINTER_NAME)
         .replace("__SCHEMA__", SETTINGS_SCHEMA))
    return s


def run_signature_check(path: Path) -> str:
    """Windows' own verdict on a file's signature: 'Valid|<subject>' or the status word. Replaceable in tests."""
    quoted = str(path).replace("'", "''")
    ps = (f"$s = Get-AuthenticodeSignature -LiteralPath '{quoted}'; Write-Output ($s.Status.ToString() + '|' + $(if ($s.SignerCertificate) {{ $s.SignerCertificate.Subject }} else {{ '' }})"
          f" + '|' + $(if ($s.SignerCertificate) {{ $s.SignerCertificate.Thumbprint }} else {{ '' }}))")
    r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True, text=True, timeout=60)
    return (r.stdout or "").strip()


def check_signature(path: Path, runner=run_signature_check, pins: dict = None) -> None:
    """The compiler must be EXACTLY a file we verified (its SHA-256 is pinned), Windows must call its signature Valid, the certificate's common name must be exactly EXPECT_SIGNER
    and its thumbprint must be the pinned one. A name alone is never enough (a subject such as 'O=NotPyrsys B.V. Ltd' would contain it)."""
    pins = COMPILER_PINS if pins is None else pins
    h = verify_bundle.sha256_file(Path(path))
    pin = pins.get(h)
    if pin is None:
        raise Refused(f"{Path(path).name} is not the compiler that was verified (its SHA-256 is {h[:16]}...). Only the pinned Inno Setup file is used.")
    parts = (runner(path).split("|") + ["", ""])[:3]
    status, subject, thumb = parts[0], parts[1], parts[2]
    m = re.search(r"(?:^|, )CN=([^,]+)", subject)
    if status != "Valid" or not m or m.group(1) != EXPECT_SIGNER or thumb.upper() != pin["thumbprint"].upper():
        raise Refused(f"{Path(path).name} is not signed by {EXPECT_SIGNER} with the pinned certificate (Windows says: {status or 'nothing'}). The compiler is not used.")


def load_folder_list() -> dict:
    out = {}
    for line in FOLDER_LIST.read_text(encoding="ascii").splitlines():
        if len(line) > 66 and line[64:66] == "  ":
            out[line[66:]] = line[:64]
    return out


def check_compiler_folder(iscc: Path, listing: dict = None) -> None:
    """ISCC.exe loads ISCmplr.dll, ISPP.dll and the compression DLLs from its own folder: every file in that folder must be exactly one we verified (CC1 00:21). An extra,
    missing or changed file refuses the compiler. The uninstall record (unins000.*) is the one thing allowed to differ."""
    listing = load_folder_list() if listing is None else listing
    root = Path(iscc).resolve().parent
    seen = {}
    for p in root.rglob("*"):
        if p.is_file() and not UNINS_RECORD.match(p.name.lower()):
            seen[p.relative_to(root).as_posix()] = verify_bundle.sha256_file(p)
    bad = sorted([f"{k} was added" for k in seen if k not in listing] + [f"{k} is missing" for k in listing if k not in seen] + [f"{k} has been changed" for k in seen if k in listing and seen[k] != listing[k]])
    if bad:
        raise Refused("The compiler's folder is not exactly the verified Inno Setup 6.7.3: " + "; ".join(bad[:4]) + (f" ... and {len(bad) - 4} more" if len(bad) > 4 else "") + ". The compiler is not used.")


def need_free(bundle: Path) -> int:
    return int(sum(p.stat().st_size for p in bundle.rglob("*") if p.is_file()) * 1.2) + (200 << 20)


def check_reads_settings(bundle: Path) -> None:
    """The setup asks where the films go and writes the answer to RYAGRAM-SETTINGS.json; a bundle whose start file or app does not read that file would put them somewhere else."""
    bat = bundle / "Open Ryagram.bat"
    dm = bundle / "tools" / "desktop_maker.py"
    ok = bat.is_file() and dm.is_file()
    if ok:
        b = bat.read_text(encoding="ascii", errors="replace")
        ok = f'--settings "%~dp0{SETTINGS_NAME}"' in b and "chosen_folders" in dm.read_text(encoding="utf-8", errors="replace")
    if not ok:
        raise Refused("This bundle does not read the folder settings the setup writes (its start file or app is older than 11-28), so the films would go where the person did not choose. Build the bundle again with the current tools.")


def build(bundle: Path, iscc: Path, out: Path, version: str, *, allow_any_drive: bool = False, signature_runner=run_signature_check, compiler_pins: dict = None,
          check_name: bool = True, check_folder: bool = True, folder_pins: dict = None, require_settings: bool = True, icon_source=None) -> dict:
    if not VERSION_OK.match(version or ""):
        raise Refused("The version label may only hold letters, digits, dot, dash and underscore (up to 20).")
    bundle, out = Path(bundle).resolve(), Path(out).resolve()
    for what, p in (("bundle", bundle), ("installer", out), ("compiler", Path(iscc))):
        if not SAFE_PATH.match(str(p)):
            raise Refused(f"The {what} path may only hold plain letters, digits, spaces and . _ - ( ) : \\ / (no braces, quotes or accented letters): {p}")
    if not (bundle / "BUNDLE-MANIFEST.json").is_file() or not (bundle / "SHA256SUMS.txt").is_file():
        raise Refused(f"{bundle} is not a bundle built by make_app_bundle.py (no BUNDLE-MANIFEST.json or SHA256SUMS.txt).")
    problems = verify_bundle.check(bundle)
    if problems:
        raise Refused("The bundle fails its own start-time check, so it is not wrapped: " + "; ".join(problems[:5]))
    if require_settings:
        check_reads_settings(bundle)
    leaks = leak_scan(bundle)
    if leaks:
        raise Refused("The bundle holds something that must never travel: " + "; ".join(str(x) for x in leaks[:5]))
    if not allow_any_drive and not re.match(r"^[dD]:", str(out)):
        raise Refused("The installer folder must be on D: (the storage rule).")
    if out.exists() and any(out.iterdir()):
        raise Refused(f"{out} is not empty. Nothing is overwritten; use a new folder.")
    iscc = Path(iscc)
    if not iscc.is_file():
        raise Refused(f"ISCC.exe was not found at {iscc}. Inno Setup is a Ryan-approved download; this script does not fetch it.")
    if check_name and iscc.name.lower() != "iscc.exe":
        raise Refused("The compiler must be the file ISCC.exe.")
    check_signature(iscc, signature_runner, compiler_pins)
    if check_folder:
        check_compiler_folder(iscc, folder_pins)
    out.mkdir(parents=True, exist_ok=True)
    try:
        if shutil.disk_usage(out).free < need_free(bundle):
            raise Refused(f"Not enough free space in {out} (about {need_free(bundle) >> 20} MB needed).")
        (out / "RYAGRAM-FOLDER.txt").write_bytes(MARKER_TEXT.encode("ascii"))
        icon = Path(icon_source) if icon_source else ICON_SOURCE
        if not icon.is_file() or verify_bundle.sha256_file(icon) != ICON_SHA256:
            raise Refused(f"The Ryagram icon ({icon}) is missing or is not the icon file pinned in brand/PINS.json, so no setup is built.")
        (out / ICON_NAME).write_bytes(icon.read_bytes())
        iss = out / "app.iss"
        iss.write_bytes(render_iss(bundle, out, version).encode("ascii"))
        r = subprocess.run([str(iscc), "/Q", str(iss)], capture_output=True, text=True, timeout=3600)
        setup = out / f"Ryagram-Setup-{version}.exe"
        if r.returncode != 0 or not setup.is_file():
            tail = " | ".join((r.stdout + r.stderr).strip().splitlines()[-4:])
            raise Refused(f"The compile did not finish (code {r.returncode}): {tail[:400]}")
        manifest = json.loads((bundle / "BUNDLE-MANIFEST.json").read_text(encoding="utf-8"))
        info = {"setup": setup.name, "bytes": setup.stat().st_size, "sha256": verify_bundle.sha256_file(setup), "version": version,
                "bundle_manifest_sha256": verify_bundle.sha256_file(bundle / "BUNDLE-MANIFEST.json"), "app_head": manifest.get("app_head"),
                "signed": False, "downloads_made": 0}
        (out / "SETUP-MANIFEST.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
        return info
    except BaseException:
        shutil.rmtree(out, ignore_errors=True)
        raise


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bundle", required=True)
    ap.add_argument("--iscc", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--version", required=True)
    ap.add_argument("--allow-any-drive", action="store_true", help="tests only")
    a = ap.parse_args(argv)
    try:
        info = build(Path(a.bundle), Path(a.iscc), Path(a.out), a.version, allow_any_drive=a.allow_any_drive)
    except Refused as e:
        print("Refused: " + str(e))
        return 2
    print(f"Built {info['setup']}  {info['bytes']:,} bytes\nSHA-256 (read this to Sam): {info['sha256']}\nNot code-signed: Windows will say Unknown publisher.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
