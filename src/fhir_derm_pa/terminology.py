# SPDX-License-Identifier: Apache-2.0
"""Canonical systems and syntax checks; no terminology-release verification."""

import re

RXNORM = "http://www.nlm.nih.gov/research/umls/rxnorm"
SNOMED = "http://snomed.info/sct"
ICD10 = "http://hl7.org/fhir/sid/icd-10-cm"
LOINC = "http://loinc.org"
UCUM = "http://unitsofmeasure.org"
LOCAL = "https://cnusrini.github.io/fhir-derm-pa/CodeSystem/severity"
EXT = "https://cnusrini.github.io/fhir-derm-pa/StructureDefinition/"
CONDITION_CLINICAL = "http://terminology.hl7.org/CodeSystem/condition-clinical"
CONDITION_VERIFICATION = "http://terminology.hl7.org/CodeSystem/condition-ver-status"
LIMITS = {"PASI": 72, "EASI": 72, "IGA": 4, "BSA": 100}


def diagnosis_code_valid(system: str, code: str) -> bool:
    """Check canonical system and code syntax, without asserting concept existence."""
    pattern = {
        SNOMED: r"[1-9][0-9]{5,17}",
        ICD10: r"[A-Z][0-9][0-9A-Z](?:\.[0-9A-Z]{1,4})?",
    }.get(system)
    return pattern is not None and re.fullmatch(pattern, code) is not None
