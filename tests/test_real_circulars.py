"""Read real circulars from ifsca.gov.in and check what the reader finds.

These download PDFs, so they're skipped by default and never run in CI. Run them
by hand, once in a while, with

    uv run pytest -m network
"""

import datetime as dt
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import pytest

from circular_reader.parse import parse
from circular_reader.pdf import read_lines

pytestmark = pytest.mark.network

DOWNLOAD = "https://ifsca.gov.in/CommonDirect/DownloadFile?id={id}&fileName={name}"
USER_AGENT = "circular-reader tests (+https://github.com/muster-up/circular-reader)"


@dataclass(frozen=True)
class Expected:
    file_id: str
    file_name: str
    number: str | None
    date: dt.date | None
    subject_starts: str | None
    recipients: int
    paragraphs: tuple[str, str]  # the first and last paragraph numbers
    in_force: str | None = "with immediate effect"
    missing: frozenset[str] = frozenset()
    # The deadlines that have a date, as (paragraph, date). Ones with no date aren't listed.
    due: tuple[tuple[str, dt.date], ...] = ()


CIRCULARS = [
    Expected(
        "fc2cfb582037f82d92801abc7778f04d",
        "Circular_Clarification_regarding_approval_requirement_on_Overseas_Direct_Investment_made_in_Capital_Market_Intermediaries__20261211_0629.pdf",
        "IFSCA-CMIR/63/2026-CMIR",
        dt.date(2026, 12, 11),
        "Clarification regarding approval requirement",
        1,
        ("1", "6"),
    ),
    Expected(
        "fc2cfb582037f82d92801abc771712f1",
        "Guidelines_on_critical_issues_to_be_discussed_during_the_meetings_of_Public_Interest_Directors_of_the_Market_Infrastructure_Institutions_20261127_1226.pdf",
        "IFSCA/CMD/MIIT/PID/2026/001",
        dt.date(2026, 11, 27),
        "Guidelines on critical issues to be discussed",
        4,
        ("1", "11"),
    ),
    Expected(
        "fc2cfb582037f82d92801abc770f5f9e",
        "Adherence_to_advisories_and_vulnerability_notes_issued_by_the_Indian_Computer_Emergency_Response_Team__CERT_In__20261125_0641.pdf",
        "IFSCA-CSD/MSC/05/2026-DCS",
        dt.date(2026, 11, 25),
        "Adherence to advisories and vulnerability notes",
        1,
        ("1", "10"),
        due=(("9", dt.date(2026, 12, 25)),),
    ),
    Expected(
        "fc2cfb582037f82d92801abc770d995c",
        "Circular_on_Amendment_to_the_Master_Circular_for_recognised_Stock_Exchanges_and_recognised_Clearing_Corporations_20261125_0114.pdf",
        "IFSCA-MIIT0IINX/1/2021-Capital Markets",
        dt.date(2026, 11, 25),
        "Amendment to the “Master Circular",
        4,
        ("1", "5"),
    ),
    Expected(
        "850da50e42b9c192894a42a7d2df2994",
        "2026_11_12_IIIO_Circular___Validity_of_CoR_20261112_0615.pdf",
        "IFSCA-Insu/CIRC/1/2021-Insurance",
        dt.date(2026, 11, 12),
        "Clarification for removing ambiguity",
        1,
        ("1", "5"),
    ),
    Expected(
        "850da50e42b9c192894a42a7d2dee585",
        "Circular_on_Format_for_reporting_of_non_compliance_s__12th_November_2026_20261112_0500.pdf",
        "IFSCA-PMTS/10/2023-Precious Metals/2026/8",
        dt.date(2026, 11, 12),
        "Format for reporting of non-compliance(s)",
        2,
        ("1", "5"),
    ),
    Expected(
        "850da50e42b9c192894a42a7d2cd0aed",
        "Reporting_Formats_for_TechFin_and_Ancillary_Services_Provider__BATF_Services_Providers_and_Global_In_house_Centres_in_IFSCs_20261104_0640.pdf",
        "4598/IFSCA-FSSD/3/2026-FSSD",
        dt.date(2026, 11, 4),
        "Reporting Norms for the TechFin",
        3,
        ("1", "5"),
    ),
    Expected(
        "850da50e42b9c192894a42a7d2a7f073",
        "Circular_Review_of_SCC_Framework_for_Trading_on_IIBX_27th_October_2026_20261028_0519.pdf",
        "IFSCA-PMTS/10/2023-Precious Metals/2026/7",
        dt.date(2026, 10, 27),
        "Review of SCC framework for trading on IIBX",
        5,
        ("1", "4"),
    ),
    Expected(
        "850da50e42b9c192894a42a7d2a1cd1d",
        "Circular_DCS_Mandating_IFSCA_NISM_Cyber_Security_Certification_F_20261027_0536.pdf",
        "IFSCA-CSD/MSC/4/2026-DCS",
        dt.date(2026, 10, 27),
        "Certification on Cyber Security",
        1,
        ("1", "10"),
    ),
    Expected(
        "850da50e42b9c192894a42a7d29fc85d",
        "Financial_Soundness_Criteria_applicable_to_existing_PSO_s__and_the_Applicant_s__desirous_of_commencing_Payment_System_20261027_0207.pdf",
        "IFSCA-FMPP0BR/12/2023-Banking-Part(2)",
        dt.date(2026, 10, 27),
        "Financial Soundness Criteria",
        2,
        ("1", "6"),
        due=(("3", dt.date(2027, 4, 27)), ("3", dt.date(2027, 9, 30))),
    ),
    # A GST circular from CBIC that IFSCA republished. It has no in-force line.
    Expected(
        "850da50e42b9c192894a42a7d2ca34ff",
        "Circular_No_257_03_2026__1__20261104_1149.pdf",
        "257/03/2026-GST",
        dt.date(2026, 10, 26),
        "Guidelines for the handling applications for GST registration",
        2,
        ("1", "10"),
        in_force=None,
        missing=frozenset({"in_force"}),
    ),
    Expected(
        "850da50e42b9c192894a42a7d26e8b88",
        "Circular___Guidelines_for_Algorithmic_Trading_on_the_Stock_Exchanges_20261016_0659.pdf",
        "IFSCA/CMD-DMIIT/ALGO/2026-27/01",
        dt.date(2026, 10, 16),
        "Guidelines for Algorithmic Trading",
        3,
        ("1", "47"),
        due=(("12", dt.date(2027, 1, 16)), ("45", dt.date(2027, 1, 16))),
    ),
    Expected(
        "91427247c5628a865846d173bc9cc2f5",
        "Advisory_on_Heightened_Cyber_Security_Risks_arising_from_Frontier_Artificial_Intelligence_Models_20260604_0359.pdf",
        "IFSCA-CSD/MSC/3/2026-DCS",
        dt.date(2026, 6, 4),
        "Advisory on Heightened Cyber Security Risks",
        1,
        ("1", "5"),
    ),
    # A framework, updated in 2026, laid out without "To", a greeting or a
    # "Subject" label. The reader should say what it can't find, not guess.
    Expected(
        "91427247c5628a865846d173bc5a240f",
        "Final_Revised_Framework_for_Ship_Leasing_20260520_1207.pdf",
        "496/IFSCA/FC/SLF/2022-23/001",
        dt.date(2022, 8, 16),
        None,
        0,
        ("2", "5"),
        in_force=None,
        missing=frozenset({"to", "subject", "paragraphs", "in_force"}),
    ),
]


def download(expected: Expected, folder: Path) -> Path:
    url = DOWNLOAD.format(id=expected.file_id, name=expected.file_name)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        path = folder / expected.file_name
        path.write_bytes(response.read())
    return path


@pytest.mark.parametrize("expected", CIRCULARS, ids=lambda e: e.number)
def test_reads_a_real_circular(expected: Expected, tmp_path: Path) -> None:
    circular = parse(read_lines(download(expected, tmp_path)))

    assert circular.number == expected.number
    assert circular.date == expected.date
    if expected.subject_starts is None:
        assert circular.subject is None
    else:
        assert circular.subject is not None
        assert circular.subject.startswith(expected.subject_starts)
    assert len(circular.to) == expected.recipients
    numbers = [p.number for p in circular.paragraphs]
    assert (numbers[0], numbers[-1]) == expected.paragraphs
    assert circular.in_force == expected.in_force
    assert set(circular.missing) == expected.missing
    dated = [(d.paragraph, d.due) for d in circular.deadlines if d.due is not None]
    assert dated == list(expected.due)
