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
    @{ Name = 'puritty';      Arguments = 'terminal'; Icon = 0; Description = 'A terminal on this computer' },
    @{ Name = 'puritty ssh';  Arguments = 'hosts';    Icon = 1; Description = 'Choose a host and connect to it over ssh' },
    @{ Name = 'puritty SFTP'; Arguments = 'sftp';     Icon = 2; Description = 'Copy files between this computer and a host' }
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
        Write-Host "Added $link"
    }
}
