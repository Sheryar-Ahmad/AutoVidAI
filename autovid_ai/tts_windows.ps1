param([string]$InputFile, [string]$OutputFile, [string]$VoiceName = '', [int]$Rate = 0)
$ErrorActionPreference = 'Stop'
$speaker = New-Object -ComObject SAPI.SpVoice
$stream = New-Object -ComObject SAPI.SpFileStream
try {
    if ($VoiceName) {
        $selectedVoice = @($speaker.GetVoices() | Where-Object { $_.GetDescription() -eq $VoiceName })
        if ($selectedVoice.Count -eq 0) { throw 'The selected Windows voice is not installed.' }
        $speaker.Voice = $selectedVoice[0]
    }
    $speaker.Rate = $Rate
    $stream.Format.Type = 22
    $stream.Open($OutputFile, 3, $false)
    $speaker.AudioOutputStream = $stream
    # SVSFIsNotXML keeps narration text from being interpreted as speech markup.
    [void]$speaker.Speak([System.IO.File]::ReadAllText($InputFile, [System.Text.Encoding]::UTF8), 16)
} finally {
    $stream.Close()
    [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($stream)
    [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($speaker)
}
