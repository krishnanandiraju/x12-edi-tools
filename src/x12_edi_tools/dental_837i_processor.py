from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime

@dataclass
class Claim:
    claim_id: str
    patient_name: str
    patient_dob: datetime
    provider_name: str
    provider_npi: str
    procedures: List[Dict[str, str]]
    total_charge: float

class Dental837IProcessorError(Exception):
    """Custom exception for Dental837IProcessor errors."""

class Dental837IProcessor:
    """
    Processor for X12 837 Institutional (837I) dental claims.

    Modeled on `dental_claim_processor.py` but validates for 837I and accepts
    common institutional service segments. This processor intentionally keeps
    parsing simple and tolerant.
    """

    def __init__(self):
        self.claims: List[Claim] = []
        self.current_claim: Optional[Claim] = None

    def process(self, x12_content: str) -> List[Claim]:
        try:
            segments = self._split_into_segments(x12_content)
            self._process_segments(segments)
            return self.claims
        except Exception as e:
            raise Dental837IProcessorError(f"Failed to process 837I claims: {str(e)}") from e

    def _split_into_segments(self, x12_content: str) -> List[List[str]]:
        segments = x12_content.strip().split('~')
        return [seg.split('*') for seg in segments if seg]

    def _process_segments(self, segments: List[List[str]]) -> None:
        for segment in segments:
            if not segment:
                continue

            segment_id = segment[0]

            if segment_id == 'ST':
                self._validate_transaction_set(segment)
            elif segment_id == 'CLM':
                self._process_clm_segment(segment)
            elif segment_id == 'NM1':
                self._process_nm1_segment(segment)
            elif segment_id == 'DMG':
                self._process_dmg_segment(segment)
            elif segment_id in ('SV2', 'SV3', 'REV'):
                self._process_sv_segment(segment)
            elif segment_id == 'SE':
                self._finalize_current_claim()

    def _validate_transaction_set(self, segment: List[str]) -> None:
        if len(segment) < 3 or segment[1] != '837' or segment[2] != 'I':
            raise Dental837IProcessorError("Invalid or non-837I transaction set")

    def _process_clm_segment(self, segment: List[str]) -> None:
        if len(segment) < 3:
            raise Dental837IProcessorError("Invalid CLM segment")

        self._finalize_current_claim()

        self.current_claim = Claim(
            claim_id=segment[1],
            patient_name="",
            patient_dob=datetime.now(),
            provider_name="",
            provider_npi="",
            procedures=[],
            total_charge=float(segment[2])
        )

    def _process_nm1_segment(self, segment: List[str]) -> None:
        if not self.current_claim or len(segment) < 4:
            return

        entity_identifier = segment[1]
        name = f"{segment[3]} {segment[2]}".strip()

        if entity_identifier == 'QC':
            self.current_claim.patient_name = name
        elif entity_identifier == '85':
            self.current_claim.provider_name = name
            if len(segment) > 9:
                self.current_claim.provider_npi = segment[9]

    def _process_dmg_segment(self, segment: List[str]) -> None:
        if not self.current_claim or len(segment) < 3:
            return

        if segment[1] == 'D8':
            try:
                self.current_claim.patient_dob = datetime.strptime(segment[2], '%Y%m%d')
            except ValueError:
                raise Dental837IProcessorError(f"Invalid date format in DMG segment: {segment[2]}")

    def _process_sv_segment(self, segment: List[str]) -> None:
        if not self.current_claim:
            return

        # Institutional service segments vary in layout; be permissive.
        code = segment[1] if len(segment) > 1 else ""
        desc = segment[2] if len(segment) > 2 else ""
        charge = segment[3] if len(segment) > 3 else "0"

        procedure = {
            "code": code,
            "description": desc,
            "charge": charge
        }
        self.current_claim.procedures.append(procedure)

    def _finalize_current_claim(self) -> None:
        if self.current_claim:
            self.claims.append(self.current_claim)
            self.current_claim = None

    def get_total_charges(self) -> float:
        return sum(claim.total_charge for claim in self.claims)

    def get_claim_count(self) -> int:
        return len(self.claims)

    def get_claim_by_id(self, claim_id: str) -> Optional[Claim]:
        return next((claim for claim in self.claims if claim.claim_id == claim_id), None)

    def __repr__(self) -> str:
        return (f"Dental837IProcessor(processed_claims={len(self.claims)}, "
                f"total_charges={self.get_total_charges():.2f})")
