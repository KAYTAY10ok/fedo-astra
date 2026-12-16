# Opt out of the usage statistics and version checks of command-line tools that Noctis ships or
# offers. To opt back in, unset the variable in ~/.bashrc.

# Convention honoured by several projects: https://consoledonottrack.com
export DO_NOT_TRACK=1
# dotnet sends usage data to Microsoft unless told otherwise.
export DOTNET_CLI_TELEMETRY_OPTOUT=1
# trivy: usage data, and version announcements fetched at every run. The vulnerability database is
# still downloaded.
export TRIVY_DISABLE_TELEMETRY=true
export TRIVY_SKIP_VERSION_CHECK=true
# Version checks: updates come from DNF.
export GRYPE_CHECK_FOR_APP_UPDATE=false
export GH_NO_UPDATE_NOTIFIER=1
# semgrep (optional module) reports metrics when it uses rules from its registry.
export SEMGREP_SEND_METRICS=off
