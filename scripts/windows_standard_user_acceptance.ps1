param(
    [Parameter(Mandatory)] [ValidatePattern('^[0-9a-f]{40}$')] [string] $Revision,
    [ValidateSet('workbench', 'dictation')] [string] $Profile = 'workbench',
    [string] $Python,
    [string] $Archive,
    [string] $ArchiveSha256,
    [string] $ManifestSha256,
    [string] $Package,
    [string] $Node,
    [ValidateSet('chrome', 'msedge')] [string] $BrowserChannel = 'chrome',
    [string] $Dumpbin,
    [string] $Stage,
    [string] $Sid,
    [switch] $Child
)
$ErrorActionPreference = 'Stop'

function Find-Dumpbin {
    param([string] $Selected)
    if ($Selected) { return (Resolve-Path -LiteralPath $Selected).Path }
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    if (-not (Test-Path -LiteralPath $vswhere -PathType Leaf)) { throw 'Existing Visual Studio discovery tool is required' }
    $installation = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if ($LASTEXITCODE -ne 0 -or -not $installation) { throw 'Existing MSVC tool installation is required' }
    $tools = @(Get-ChildItem -Path (Join-Path $installation 'VC\Tools\MSVC\*\bin\Hostx64\x64\dumpbin.exe') -File |
        Sort-Object FullName -Descending)
    if (-not $tools.Count) { throw 'Existing MSVC dumpbin is required' }
    return $tools[0].FullName
}

if ($Child) {
    $application = Join-Path $Stage 'application'
    $scratch = Join-Path $Stage 'scratch'
    $childStage = 'token'
    try {
        $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
        $groups = (& "$env:SystemRoot\System32\whoami.exe" /groups /fo csv /nh) -join "`n"
        if ($identity.User.Value -ne $Sid -or $groups -notmatch '"S-1-16-8192"') {
            throw 'Expected the disposable user with a medium-integrity token'
        }
        $env:TEMP = $env:TMP = Join-Path $scratch 'temp'
        $env:AEGIS_DATA_ROOT = Join-Path $scratch 'data'
        $env:AEGIS_PYTHON = Join-Path $Stage 'runtime\python\python.exe'
        $env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
        Set-Location -LiteralPath $application
        if ($Profile -eq 'dictation') {
            $configuration = Get-Content -LiteralPath (Join-Path $Stage 'dictation-profile.json') -Raw | ConvertFrom-Json
            $env:AEGIS_PYTHON = Join-Path $Stage 'bootstrap\runtime\python\python.exe'
            $env:NODE_PATH = Join-Path $Stage 'tools\node_modules'
            $env:LOCALAPPDATA = Join-Path $scratch 'local-app-data'
            $env:APPDATA = Join-Path $scratch 'app-data'
            New-Item -ItemType Directory -Path $env:LOCALAPPDATA, $env:APPDATA | Out-Null
            $preflight = & $env:AEGIS_PYTHON -I -B scripts/standard_user_preflight.py --token-only | ConvertFrom-Json
            if ($LASTEXITCODE -ne 0 -or $preflight.platform -ne 'Windows' -or $preflight.python -ne '3.15.3' -or
                $preflight.identity_sid -ne $Sid -or $preflight.windows_standard_user -ne 'candidate_non_admin' -or
                $preflight.medium_integrity -ne $true -or $preflight.admin_membership -ne $false -or
                $preflight.elevated_admin -ne $false -or $configuration.revision -ne $Revision) {
                throw 'Dictate standard-user token, runtime or source verification failed'
            }
            # This proves the tested stage is read-only to this account, not an OS sandbox.
            $childStage = 'staged_write_refusal'
            foreach ($folder in @('application', 'bootstrap', 'inputs', 'tools')) {
                $probe = Join-Path (Join-Path $Stage $folder) 'standard-user-write-probe'
                $denied = $false
                try { [IO.File]::WriteAllText($probe, 'synthetic permission probe') }
                catch [UnauthorizedAccessException] { $denied = $true }
                if (-not $denied) { throw 'The standard user could write outside the staged scratch directory' }
            }
            $details = Join-Path $scratch 'dictation-qualification.json'
            $childStage = 'qualification'
            & $env:AEGIS_PYTHON -I -B scripts/qualify_dictation.py `
                --archive (Join-Path $Stage 'inputs\dictation.zip') --expect-archive $configuration.archive_sha256 `
                --expect-manifest $configuration.manifest_sha256 --expect-source $Revision `
                --audio (Join-Path $Stage 'inputs\public-reference.wav') --node (Join-Path $Stage 'tools\node.exe') `
                --browser-channel $configuration.browser_channel --windows-standard-user --expected-user-sid $Sid `
                --dumpbin $configuration.dumpbin --output $details | Out-Null
            if ($LASTEXITCODE -ne 0) { throw 'Dictate standard-user qualification failed' }
            $childStage = 'receipt_binding'
            $qualification = Get-Content -LiteralPath $details -Raw | ConvertFrom-Json
            if ($qualification.status -ne 'passed' -or $qualification.scope -ne 'windows_standard_user_public_fixture_software_only' -or
                $qualification.source_revision -ne $Revision -or $qualification.archive_sha256 -ne $configuration.archive_sha256 -or
                $qualification.manifest_sha256 -ne $configuration.manifest_sha256 -or
                $qualification.standard_user.identity_sid -ne $Sid) { throw 'Dictate qualification receipt is not bound to this run' }
            @{
                schema_version = 1; status = 'passed'; profile = 'dictation'
                source_commit = $Revision; platform = $preflight.platform; architecture = $preflight.architecture
                python = $preflight.python; runtime_sha256 = (Get-FileHash $env:AEGIS_PYTHON).Hash.ToLowerInvariant()
                archive_sha256 = $configuration.archive_sha256; manifest_sha256 = $configuration.manifest_sha256
                node_sha256 = (Get-FileHash (Join-Path $Stage 'tools\node.exe')).Hash.ToLowerInvariant()
                qualification_sha256 = (Get-FileHash $details).Hash.ToLowerInvariant()
                standard_user = $true; medium_integrity = $true; admin_group = $false; elevated_admin = $false
                staged_source_runtime_and_inputs_read_only = $true
                scope = 'github_hosted_standard_user_public_fixture_software_only'
                physical_microphone = 'not_evaluated'; managed_device_policy = 'not_evaluated'; domain_accuracy = 'not_evaluated'
                sandbox_qualified = $false; clean_windows_dependency_closure = 'not_established'
            } | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $scratch 'receipt.json') -Encoding utf8
            exit 0
        }
        $preflight = & $env:AEGIS_PYTHON -I -B scripts/standard_user_preflight.py | ConvertFrom-Json
        if ($LASTEXITCODE -ne 0 -or $preflight.platform -ne 'Windows' -or
            $preflight.python -ne '3.15.3' -or $preflight.windows_standard_user -ne 'candidate_non_admin' -or
            $preflight.admin_membership -ne $false -or $preflight.elevated_admin -ne $false -or
            -not $preflight.application.ok -or $preflight.application.revisions.workbench -ne $Revision) {
            throw 'Standard-user token, runtime or source verification failed'
        }
        $doctor = & "$env:SystemRoot\System32\cmd.exe" /d /c call START_WINDOWS.cmd | ConvertFrom-Json
        if ($LASTEXITCODE -ne 0 -or -not $doctor.suite.ok -or $doctor.python -ne $preflight.python) {
            throw 'Workbench launcher acceptance failed under the standard user'
        }
        & (Join-Path $scratch 'archive\scripts\windows_portable_acceptance.ps1')
        @{
            source_commit = $Revision
            platform = $preflight.platform
            architecture = $preflight.architecture
            python = $preflight.python
            runtime_sha256 = (Get-FileHash $env:AEGIS_PYTHON).Hash.ToLowerInvariant()
            manifest_sha256 = (Get-FileHash (Join-Path $application 'release-manifest.json')).Hash.ToLowerInvariant()
            standard_user = $true
            medium_integrity = $true
            admin_group = $false
            elevated_admin = $false
            workbench_launcher = 'passed'
            archive_portable = 'passed'
        } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $scratch 'receipt.json')
    } catch {
        if ($Profile -eq 'dictation') {
            @{status='failed'; stage=$childStage; failure='dictation_standard_user_child_failed'} |
                ConvertTo-Json | Set-Content -LiteralPath (Join-Path $scratch 'failure.json') -Encoding utf8
        } else { $_ | Out-String | Set-Content -LiteralPath (Join-Path $scratch 'failure.log') }
        exit 1
    }
    exit 0
}

if ($env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or $env:GITHUB_EVENT_NAME -ne 'workflow_dispatch') {
    throw 'This test creates a temporary account on manually dispatched GitHub-hosted Windows runners only'
}
if ((git rev-parse HEAD) -ne $Revision -or (Get-Service seclogon).StartType -eq 'Disabled') {
    throw 'Exact source and Windows Secondary Logon are required'
}
if ($Profile -eq 'dictation' -and (-not $Archive -or -not $Package -or -not $Node -or
        $ArchiveSha256 -notmatch '^[0-9a-f]{64}$' -or $ManifestSha256 -notmatch '^[0-9a-f]{64}$')) {
    throw 'Dictate requires the already-built package, archive, reviewed hashes and Node development executable'
}
$workspace = Split-Path $PSScriptRoot -Parent
$userName = 'aegis' + [Guid]::NewGuid().ToString('N').Substring(0, 12)
$stage = Join-Path $env:ProgramData $userName
$application = Join-Path $stage 'application'
$runtime = Join-Path $stage 'runtime'
$scratch = Join-Path $stage 'scratch'
$account = $null
$process = $null
$dictationResult = $null
$startupObservation = @{scope='parent_observation_not_effective_access'; stage='not_started';
    application_dacl_protected=$null; exact_sid_allow_read_execute=$null;
    child_entrypoint_present=$null; child_entrypoint_sha256=$null; child_exit_code=$null}
$completed = $false
$failureStage = 'prepare'
$summaryDestination = Join-Path $env:RUNNER_TEMP 'aegis-dictation-windows-standard-user.json'
$detailDestination = Join-Path $env:RUNNER_TEMP 'aegis-dictation-windows-qualification.json'
$failureDestination = Join-Path $env:RUNNER_TEMP 'aegis-dictation-windows-standard-user-failure.json'
if ($Profile -eq 'dictation' -and (@($summaryDestination, $detailDestination, $failureDestination) |
        Where-Object { Test-Path -LiteralPath $_ })) {
    throw 'Dictate standard-user evidence paths must be new for this run'
}
try {
    New-Item -ItemType Directory -Path $stage, $scratch, (Join-Path $scratch 'temp') | Out-Null
    & $Python -I -B (Join-Path $workspace 'scripts/build_bundle.py') --destination $application
    if ($LASTEXITCODE -ne 0) { throw 'Workbench export failed' }
    if ($Profile -eq 'dictation') {
        if ((Get-FileHash -LiteralPath $Archive).Hash.ToLowerInvariant() -ne $ArchiveSha256) {
            throw 'Dictate archive digest mismatch'
        }
        $verified = & $Python -I -B (Join-Path $workspace 'scripts/dictation_bundle.py') verify `
            --package $Package --expect-manifest $ManifestSha256 | ConvertFrom-Json
        if ($LASTEXITCODE -ne 0 -or -not $verified.ok -or $verified.target -ne 'windows-amd64' -or
            $verified.source_revision -ne $Revision) { throw 'The Dictate bootstrap package is not verified for this source' }
        $Dumpbin = Find-Dumpbin -Selected $Dumpbin
        $inputs = Join-Path $stage 'inputs'
        $tools = Join-Path $stage 'tools'
        New-Item -ItemType Directory -Path $inputs, $tools | Out-Null
        Copy-Item -LiteralPath $Package -Destination (Join-Path $stage 'bootstrap') -Recurse
        Copy-Item -LiteralPath $Archive -Destination (Join-Path $inputs 'dictation.zip')
        Copy-Item -LiteralPath $Node -Destination (Join-Path $tools 'node.exe')
        # Development dependencies stay outside the standalone application and its inventory.
        Copy-Item -LiteralPath (Join-Path $workspace 'modules/aegisarchive/node_modules') `
            -Destination (Join-Path $tools 'node_modules') -Recurse
        $fixture = Join-Path $inputs 'public-reference.wav'
        & $Python -I -B -c 'import runpy,sys; from pathlib import Path; q=runpy.run_path(sys.argv[1]); q["inputs"].fetch(q["FIXTURE"]["url"],q["FIXTURE"]["sha256"],Path(sys.argv[2]))' `
            (Join-Path $workspace 'scripts/qualify_dictation.py') $fixture
        if ($LASTEXITCODE -ne 0) { throw 'Pinned public fixture preparation failed' }
        @{revision=$Revision; archive_sha256=$ArchiveSha256; manifest_sha256=$ManifestSha256;
          browser_channel=$BrowserChannel; dumpbin=$Dumpbin} | ConvertTo-Json |
            Set-Content -LiteralPath (Join-Path $stage 'dictation-profile.json') -Encoding utf8
    } else {
        Copy-Item -LiteralPath (Join-Path $workspace 'modules/aegisarchive/runtime') -Destination $runtime -Recurse
        Copy-Item -LiteralPath (Join-Path $application 'modules/aegisarchive') -Destination (Join-Path $scratch 'archive') -Recurse
        Copy-Item -LiteralPath $runtime -Destination (Join-Path $scratch 'archive/runtime') -Recurse
    }

    $failureStage = 'account'
    $password = ConvertTo-SecureString ('A9!' + [Guid]::NewGuid().ToString('N')) -AsPlainText -Force
    $account = New-LocalUser -Name $userName -Password $password
    if ($account.SID.Value -notin (Get-LocalGroupMember -SID 'S-1-5-32-545').SID.Value) {
        Add-LocalGroupMember -SID 'S-1-5-32-545' -Member $account
    }
    $sid = $account.SID.Value
    & icacls.exe $stage /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' "*${sid}:(OI)(CI)RX" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Cannot protect the staged source and runtime' }
    & icacls.exe $scratch /grant:r "*${sid}:(OI)(CI)M" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Cannot grant the expected scratch-only access' }

    # The exported application has its own private ACL from mkdir(0700).
    # Give only the disposable account read and execute access to this copy.
    & icacls.exe $application /grant:r "*${sid}:(OI)(CI)RX" /T /Q | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Cannot grant read access to the staged Workbench export' }

    $credential = [PSCredential]::new("$env:COMPUTERNAME\$userName", $password)
    $script = Join-Path $application 'scripts/windows_standard_user_acceptance.ps1'
    if ($Profile -eq 'dictation') {
        $startupObservation.stage = 'parent_application_observation'
        $acl = Get-Acl -LiteralPath $application
        $startupObservation.application_dacl_protected = $acl.AreAccessRulesProtected
        $rx = [Security.AccessControl.FileSystemRights]::ReadAndExecute
        $startupObservation.exact_sid_allow_read_execute = @($acl.GetAccessRules(
            $true, $true, [Security.Principal.SecurityIdentifier]) | Where-Object {
                $_.IdentityReference.Value -eq $sid -and $_.AccessControlType -eq 'Allow' -and
                ($_.FileSystemRights -band $rx) -eq $rx -and
                -not ($_.PropagationFlags -band [Security.AccessControl.PropagationFlags]::InheritOnly)
            }).Count -gt 0
        $startupObservation.child_entrypoint_present = Test-Path -LiteralPath $script -PathType Leaf
        if ($startupObservation.child_entrypoint_present) {
            $startupObservation.child_entrypoint_sha256 = (Get-FileHash -LiteralPath $script).Hash.ToLowerInvariant()
        }
        $startupObservation.stage = 'child_start_requested'
    }
    $arguments = "-NoProfile -NonInteractive -File `"$script`" -Child -Profile $Profile -Stage `"$stage`" -Sid $sid -Revision $Revision"
    $failureStage = 'standard_user_child'
    $process = Start-Process -FilePath (Join-Path $PSHOME 'pwsh.exe') -ArgumentList $arguments -Credential $credential `
        -UseNewEnvironment -LoadUserProfile -WorkingDirectory $application -PassThru
    if ($Profile -eq 'dictation') { $startupObservation.stage = 'child_process_created' }
    $timeout = if ($Profile -eq 'dictation') { 1200000 } else { 300000 }
    if (-not $process.WaitForExit($timeout)) {
        if ($Profile -eq 'dictation') { $startupObservation.stage = 'child_timed_out' }
        throw 'Standard-user test timed out'
    }
    if ($Profile -eq 'dictation') {
        $startupObservation.stage = 'child_exited'
        $startupObservation.child_exit_code = $process.ExitCode
    }
    if ($process.ExitCode -ne 0) {
        $failure = Join-Path $scratch 'failure.log'
        if (Test-Path -LiteralPath $failure) { Get-Content -LiteralPath $failure | Write-Host }
        throw "Standard-user test failed with exit $($process.ExitCode)"
    }
    $receipt = Join-Path $scratch 'receipt.json'
    $result = Get-Content -LiteralPath $receipt -Raw | ConvertFrom-Json -AsHashtable
    if ($result.source_commit -ne $Revision -or -not $result.standard_user) { throw 'Missing receipt for the expected source' }
    $result.run_id = $env:GITHUB_RUN_ID
    $result.runner_image = $env:ImageOS
    $result.runner_image_version = $env:ImageVersion
    if ($Profile -eq 'dictation') {
        if ($result.status -ne 'passed' -or $result.profile -ne 'dictation' -or
            $result.archive_sha256 -ne $ArchiveSha256 -or $result.manifest_sha256 -ne $ManifestSha256 -or
            $result.qualification_sha256 -ne (Get-FileHash (Join-Path $scratch 'dictation-qualification.json')).Hash.ToLowerInvariant()) {
            throw 'Dictate receipt identity mismatch'
        }
        $dictationResult = $result
        $startupObservation.stage = 'child_receipt_verified'
    } else {
        $destination = Join-Path $env:RUNNER_TEMP 'aegis-windows-standard-user.json'
        $result | ConvertTo-Json | Set-Content -LiteralPath $destination
        Get-FileHash -LiteralPath $destination
    }
    $completed = $true
} finally {
    $cleanupErrors = @()
    $childFailureStage = $null
    if ($Profile -eq 'dictation') {
        $details = Join-Path $scratch 'dictation-qualification.json'
        if (Test-Path -LiteralPath $details) {
            Copy-Item -LiteralPath $details -Destination $detailDestination -ErrorAction Continue -ErrorVariable +cleanupErrors
        }
        $childFailure = Join-Path $scratch 'failure.json'
        if (Test-Path -LiteralPath $childFailure) {
            try {
                $failed = Get-Content -LiteralPath $childFailure -Raw | ConvertFrom-Json
                if ($failed.stage -in @('token', 'staged_write_refusal', 'qualification', 'receipt_binding')) {
                    $childFailureStage = $failed.stage
                }
            } catch { $cleanupErrors += 'Child failure evidence could not be read' }
        }
    }
    if ($process -and -not $process.HasExited) {
        & taskkill.exe /PID $process.Id /T /F | Out-Null
        if ($LASTEXITCODE -ne 0) { $cleanupErrors += 'test process could not be stopped' }
    }
    if ($account) {
        Get-CimInstance -ClassName Win32_UserProfile -Filter "SID='$($account.SID.Value)'" `
            -ErrorAction Continue -ErrorVariable +cleanupErrors |
            Remove-CimInstance -ErrorAction Continue -ErrorVariable +cleanupErrors
        Remove-LocalUser -SID $account.SID -ErrorAction Continue -ErrorVariable +cleanupErrors
    }
    if (Test-Path -LiteralPath $stage) {
        Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction Continue -ErrorVariable +cleanupErrors
    }
    if ($Profile -eq 'dictation') {
        if (-not $dictationResult) {
            $dictationResult = @{schema_version=1; profile='dictation'; source_commit=$Revision;
                archive_sha256=$ArchiveSha256; manifest_sha256=$ManifestSha256; run_id=$env:GITHUB_RUN_ID;
                scope='github_hosted_standard_user_public_fixture_software_only';
                physical_microphone='not_evaluated'; managed_device_policy='not_evaluated'; domain_accuracy='not_evaluated'}
        }
        $dictationResult.startup = $startupObservation
        $dictationResult.cleanup = if ($cleanupErrors.Count) { 'failed' } else { 'passed' }
        $dictationResult.status = if ($completed -and -not $cleanupErrors.Count) { 'passed' } else { 'failed' }
        if ($dictationResult.status -ne 'passed') {
            @{status='failed'; stage=$(if ($cleanupErrors.Count) { 'cleanup' } else { $failureStage });
              child_stage=$childFailureStage; startup=$startupObservation;
              scope='github_hosted_standard_user_public_fixture_software_only'; source_commit=$Revision} |
                ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $failureDestination -Encoding utf8
        }
        # Publish success only after the disposable account, profile and stage are removed.
        $dictationResult | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $summaryDestination -Encoding utf8
        Get-FileHash -LiteralPath $summaryDestination
    }
    if ($cleanupErrors.Count) { throw 'Temporary Windows test account or staging cleanup was incomplete' }
}
