"""Decode LZ-String base64 used by native Excalidraw notes, without dependencies.

Algorithm compatible with pieroxy/lz-string (MIT), _decompress. Source:
https://github.com/pieroxy/lz-string . Used only to expose existing scene data.
"""
import re


def decompress_base64(value):
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/="
    value = re.sub(r"\s+", "", value)
    if not value:
        raise ValueError("Empty compressed scene")
    values = [alphabet.index(c) for c in value]
    index, bit_mask, current = 1, 32, values[0]

    def read_bits(count):
        nonlocal index, bit_mask, current
        result = 0
        for power in range(count):
            result |= int(bool(current & bit_mask)) << power
            bit_mask >>= 1
            if not bit_mask:
                bit_mask = 32
                current = values[index] if index < len(values) else 0
                index += 1
        return result

    dictionary = {0: "", 1: "", 2: ""}
    first = read_bits(2)
    if first == 2:
        return ""
    if first not in (0, 1):
        raise ValueError("Invalid initial LZ code")
    word = chr(read_bits(8 if first == 0 else 16))
    dictionary[3] = word
    output = [word]
    dictionary_size, width, enlarge_in = 4, 3, 4
    while index <= len(values) + 1:
        code = read_bits(width)
        if code in (0, 1):
            dictionary[dictionary_size] = chr(read_bits(8 if code == 0 else 16))
            code = dictionary_size
            dictionary_size += 1
            enlarge_in -= 1
        elif code == 2:
            # JavaScript strings use UTF-16 code units, including surrogate pairs.
            return "".join(output).encode("utf-16-le", "surrogatepass").decode("utf-16-le")
        if enlarge_in == 0:
            enlarge_in = 1 << width
            width += 1
        if code in dictionary:
            entry = dictionary[code]
        elif code == dictionary_size:
            entry = word + word[0]
        else:
            raise ValueError("Invalid LZ dictionary reference")
        output.append(entry)
        dictionary[dictionary_size] = word + entry[0]
        dictionary_size += 1
        enlarge_in -= 1
        word = entry
        if enlarge_in == 0:
            enlarge_in = 1 << width
            width += 1
    raise ValueError("Truncated compressed scene")
