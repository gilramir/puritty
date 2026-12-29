# Adds puritty to your Start menu: three entries, puritty (a terminal on this
# computer), puritty ssh (the list of your hosts) and puritty SFTP (a host's
# files), each with its icon, which puritty.exe holds. They start the
# puritty.exe beside this script, where it is now: run this again after
# moving the folder. No administrator's rights are needed.
#
#   install-shortcuts.cmd             add them to the Start menu
#   install-shortcuts.cmd -Desktop    and to the desktop
#   install-shortcuts.cmd -Remove     take them away from both
#
# An entry of the same name made by puritty's MSI, for you alone, is left as
# it is.
param([switch] $Desktop, [switch] $Remove,
      [string] $StartMenuFolder = [Environment]::GetFolderPath('Programs'),
      [string] $DesktopFolder = [Environment]::GetFolderPath('DesktopDirectory'))
$ErrorActionPreference = 'Stop'

$exe = Join-Path $PSScriptRoot 'puritty.exe'
$entries = @(
    @{ Name = 'puritty';      Arguments = 'terminal'; Icon = 0; Id = ''; Description = 'A terminal on this computer' },
    @{ Name = 'puritty ssh';  Arguments = 'hosts';    Icon = 1; Id = 'GilbertRamirez.puritty.ssh'; Description = 'Choose a host and connect to it over ssh' },
    @{ Name = 'puritty SFTP'; Arguments = 'sftp';     Icon = 2; Id = 'GilbertRamirez.puritty.sftp'; Description = 'Copy files between this computer and a host' }
)
$shell = New-Object -ComObject WScript.Shell

# whether the MSI put its entries in this Start menu: it says where it is
$installed = (Get-ItemProperty -Path 'HKCU:\Software\puritty' -Name InstallDir -ErrorAction SilentlyContinue).InstallDir
function Test-Installed([string] $link) {
    if (-not $installed -or -not (Test-Path -LiteralPath $link)) { return $false }
    $target = $shell.CreateShortcut($link).TargetPath
    return $target -eq (Join-Path $installed 'puritty.exe') -and $target -ne $exe
}

if ($Remove) {
    foreach ($folder in $StartMenuFolder, $DesktopFolder) {
        foreach ($e in $entries) {
            $link = Join-Path $folder ($e.Name + '.lnk')
            if ((Test-Path -LiteralPath $link) -and -not (Test-Installed $link)) {
                Remove-Item -LiteralPath $link
                Write-Host "Removed $link"
            }
        }
    }
    exit 0
}

if (-not (Test-Path -LiteralPath $exe)) {
    Write-Host "There is no puritty.exe beside this script. Unzip the whole folder first, then run it there."
    exit 1
}
# The id the taskbar finds an entry's windows by, which WScript.Shell cannot
# write: the shell's own interface can.
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
[StructLayout(LayoutKind.Sequential, Pack = 4)] public struct PurittyKey { public Guid Set; public uint Id; }
[StructLayout(LayoutKind.Sequential)] public struct PurittyValue { public ushort Type; public ushort A, B, C; public IntPtr Text; public IntPtr D; }
[ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IPurittyStore {
    void GetCount(out uint n);
    void GetAt(uint i, out PurittyKey key);
    void GetValue(ref PurittyKey key, out PurittyValue value);
    void SetValue(ref PurittyKey key, ref PurittyValue value);
    void Commit();
}
public static class PurittyLink {
    [DllImport("shell32.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
    static extern void SHGetPropertyStoreFromParsingName(string path, IntPtr bind, int flags, ref Guid iid, out IPurittyStore store);
    public static void SetId(string link, string id) {
        Guid iid = typeof(IPurittyStore).GUID;
        IPurittyStore store;
        SHGetPropertyStoreFromParsingName(link, IntPtr.Zero, 2, ref iid, out store); // 2: to write
        PurittyKey key = new PurittyKey { Set = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), Id = 5 };
        PurittyValue value = new PurittyValue { Type = 31, Text = Marshal.StringToCoTaskMemUni(id) };
        try { store.SetValue(ref key, ref value); store.Commit(); }
        finally { Marshal.FreeCoTaskMem(value.Text); Marshal.ReleaseComObject(store); }
    }
}
'@

$folders = @($StartMenuFolder)
if ($Desktop) { $folders += $DesktopFolder }
foreach ($folder in $folders) {
    foreach ($e in $entries) {
        $link = Join-Path $folder ($e.Name + '.lnk')
        if (Test-Installed $link) {
            Write-Host "Left as it is, puritty's installer made it: $link"
            continue
        }
        $s = $shell.CreateShortcut($link)
        $s.TargetPath = $exe
        $s.Arguments = $e.Arguments
        $s.IconLocation = "$exe,$($e.Icon)"
        $s.Description = $e.Description
        $s.WorkingDirectory = '%USERPROFILE%'
        $s.Save()
        if ($e.Id) { [PurittyLink]::SetId($link, $e.Id) }
        Write-Host "Added $link"
    }
}
