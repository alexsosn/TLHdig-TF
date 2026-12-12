"""Byte-level helpers kept from the one-off Beta 0.4 migration audit (#174).

The audit ran once, over the pinned source in `programs/corpus.sha256`. Its record is
`reports/beta04-repair-audit.json`; what review accepted from it is the active policy in
`programs/patches.yaml` and `programs/excluded.txt`. Its candidate outputs and staging
script were retired once that policy existed, so nothing here can be mistaken for it.
`qname_patches` is still used by `beta04_kub50123.py` and its tests.
"""
import re
from xml.parsers import expat

from lxml import etree
from tlhdig import repair

QNAME = b"AO:-LineNrExpl"
VALID_QNAME = b"AO:LineNrExpl"
QNAME_TAG = re.compile(rb"</?AO:-LineNrExpl(?=[\s/>])")


def parse_error(data):
    try:
        expat.ParserCreate(namespace_separator="}").Parse(data, True)
        etree.fromstring(data, etree.XMLParser(resolve_entities=False, no_network=True))
    except (expat.ExpatError, etree.XMLSyntaxError) as exc:
        return str(exc)
    return None


def qname_patches(data):
    """Unique local byte targets; change only the illegal QName, not its content."""
    result = []
    current = data
    while (m := QNAME_TAG.search(current)) is not None:
        start, end = m.span()
        for extra in (0, 16, 32, 64, 128, 256, 512, 1024):
            old = current[start:end + extra]
            # Uniqueness context must not bisect a UTF-8 character. This keeps
            # manifests portable without surrogateescape-dependent YAML.
            try:
                old.decode('utf8')
            except UnicodeDecodeError:
                continue
            if current.count(old) == 1:
                new = old[:end-start].replace(QNAME, VALID_QNAME) + old[end-start:]
                result.append(repair.Patch(old, new, "candidate: namespace local name begins with hyphen; compare AO:LineNrExpl"))
                current = current.replace(old, new, 1)
                break
        else:
            raise ValueError("ambiguous QName patch")
    # Direct replacement is the independent whole-file expectation.
    expected = QNAME_TAG.sub(lambda m: m.group().replace(QNAME, VALID_QNAME), data)
    assert current == expected
    return result
