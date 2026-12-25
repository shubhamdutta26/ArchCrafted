"""Run an offline fixture with all three standard streams connected to a PTY."""
import errno
import os
import pty
import select
import subprocess
import time


def run_pty(args, script_input=b"", timeout=10):
    master, slave = pty.openpty()
    process = None
    try:
        process = subprocess.Popen(args, stdin=slave, stdout=slave, stderr=slave)
        os.close(slave)
        slave = None
        if script_input:
            os.write(master, script_input)
        chunks = []
        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not select.select([master], [], [], remaining)[0]:
                raise subprocess.TimeoutExpired(args, timeout)
            try:
                chunk = os.read(master, 65536)
            except OSError as error:
                if error.errno != errno.EIO:
                    raise
                break  # Linux PTY master reports EIO when the slave closes.
            if not chunk:
                break
            chunks.append(chunk)
        status = process.wait(timeout=max(0.01, deadline - time.monotonic()))
        output = b"".join(chunks).decode("utf-8", errors="replace").replace("\r\n", "\n")
        return subprocess.CompletedProcess(args, status, stdout=output)
    finally:
        if process is not None and process.poll() is None:
            process.kill()
            process.wait()
        if slave is not None:
            os.close(slave)
        os.close(master)
