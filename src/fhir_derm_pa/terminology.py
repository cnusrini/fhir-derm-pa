# SPDX-License-Identifier: Apache-2.0
"""Small, explicit offline bindings; never a substitute for licensed terminology releases."""

RXNORM = "http://www.nlm.nih.gov/research/umls/rxnorm"
SNOMED = "http://snomed.info/sct"
ICD10 = "http://hl7.org/fhir/sid/icd-10-cm"
LOINC = "http://loinc.org"
UCUM = "http://unitsofmeasure.org"
LOCAL = "https://cnusrini.github.io/fhir-derm-pa/CodeSystem/severity"
EXT = "https://cnusrini.github.io/fhir-derm-pa/StructureDefinition/"
DIAGNOSES = {SNOMED: {"9014002", "24079001"}, ICD10: {"L40.0", "L40.9", "L20.9", "L20.89"}}
LIMITS = {"PASI": 72, "EASI": 72, "IGA": 4, "BSA": 100}
