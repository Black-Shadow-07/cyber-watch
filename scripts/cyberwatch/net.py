"""Reading an answer from a web server with a limit on the whole time.

The timeout of urlopen counts from one piece of data to the next, so a server that sends a byte now and then could hold
the collector for ever."""
import time


def read_all(response, max_bytes, seconds):
    """At most max_bytes of the answer. Raises TimeoutError when it takes longer than this many seconds."""
    end, parts, size = time.monotonic() + seconds, [], 0
    while size < max_bytes:
        if time.monotonic() > end:
            raise TimeoutError(f"no full answer in {seconds} seconds")
        part = response.read1(min(65536, max_bytes - size))
        if not part:
            break
        parts.append(part)
        size += len(part)
    return b"".join(parts)
