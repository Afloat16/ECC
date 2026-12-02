'use strict';

const fs = require('fs');

const DEFAULT_TRANSCRIPT_TAIL_BYTES = 256 * 1024;

/** Last `tailBytes` of a regular file as UTF-8; null for unreadable or special files. */
function readFileTail(filePath, tailBytes, options = {}) {
  let fd;
  try {
    // Opening a FIFO for reading must not wait for a writer before we can reject it.
    fd = fs.openSync(filePath, fs.constants.O_RDONLY | (fs.constants.O_NONBLOCK || 0));
  } catch {
    return null;
  }

  try {
    const stat = fs.fstatSync(fd);
    if (!stat.isFile()) return null;
    const size = stat.size;
    const start = Math.max(0, size - tailBytes);
    const length = size - start;
    if (length <= 0) {
      return { text: '', truncated: false, ...(options.includeByteLength ? { byteLength: 0 } : {}) };
    }

    const buffer = Buffer.alloc(length);
    let bytesRead = 0;
    while (bytesRead < length) {
      const count = fs.readSync(fd, buffer, bytesRead, length - bytesRead, start + bytesRead);
      if (count === 0) break;
      bytesRead += count;
    }
    return {
      text: buffer.toString('utf8', 0, bytesRead),
      truncated: start > 0,
      ...(options.includeByteLength ? { byteLength: bytesRead } : {})
    };
  } catch {
    return null;
  } finally {
    try {
      fs.closeSync(fd);
    } catch {
      /* ignore */
    }
  }
}

module.exports = { DEFAULT_TRANSCRIPT_TAIL_BYTES, readFileTail };
