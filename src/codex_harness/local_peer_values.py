def linux_peer_uid(text: str, client_port: int, server_port: int) -> int | None:
    local = f"0100007F:{client_port:04X}"
    remote = f"0100007F:{server_port:04X}"
    for line in text.splitlines()[1:]:
        fields = line.split()
        if len(fields) >= 8 and fields[1:4] == [local, remote, "01"]:
            return int(fields[7])
    return None


def mac_peer_uid(text: str, client_port: int, server_port: int) -> int | None:
    connection = f"n127.0.0.1:{client_port}->127.0.0.1:{server_port}"
    owner = None
    for line in text.splitlines():
        if line.startswith("p"):
            owner = None
        elif line.startswith("u"):
            owner = int(line[1:])
        elif line == connection:
            return owner
    return None


def windows_peer_script(client_port: int, server_port: int) -> str:
    return (
        "$ErrorActionPreference='Stop'; "
        f"$connections=Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort {client_port} "
        f"-RemoteAddress 127.0.0.1 -RemotePort {server_port} -State Established; "
        "$current=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value; "
        "foreach($connection in $connections) { "
        "$process=Get-CimInstance Win32_Process -Filter ('ProcessId='+$connection.OwningProcess); "
        "$owner=Invoke-CimMethod -InputObject $process -MethodName GetOwnerSid; "
        "if($owner.ReturnValue -eq 0 -and $owner.Sid -eq $current) { Write-Output 'True'; break } }"
    )
