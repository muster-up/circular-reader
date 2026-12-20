"""Each test is a short excerpt in the layout of a real IFSCA circular.

The excerpts keep the layout and cut the paragraphs short. Officers' names are
left out on purpose.
"""

import datetime as dt
from textwrap import dedent

from circular_reader.circular import Circular
from circular_reader.parse import parse
from circular_reader.pdf import clean_lines


def read(text: str) -> Circular:
    return parse(clean_lines(dedent(text)))


# The layout most IFSCA circulars use, from the CERT-In circular of November 25, 2026.
CERT_IN = """
    Page 1 of 4
    CIRCULAR
    IFSCA-CSD/MSC/05/2026-DCS November 25, 2026
    To,
    All Regulated Entities in the International Financial Services Centres (IFSCs)
    Dear Madam/Sir,
    Sub: Adherence to advisories and vulnerability notes issued by the Indian
    Computer Emergency Response Team (CERT-In)

    1. IFSCA, vide circular dated March 10, 2025, issued the Guidelines, as amended
    vide circular IFSCA-
    CSD/MSC/1/2026-DCS dated March 10, 2026.

    2. CERT-In regularly issues advisories and vulnerability notes.
    3. Towards this effect, all REs shall:
    a) Put in place a mechanism for the timely receipt of advisories.
    b) Assess the applicability of each advisory.

    Page 2 of 4

    4. This Circular shall come into force with immediate effect.
    Yours Faithfully,
    Chief General Manager
    """


def test_reads_the_common_layout() -> None:
    circular = read(CERT_IN)

    assert circular.number == "IFSCA-CSD/MSC/05/2026-DCS"
    assert circular.date == dt.date(2026, 11, 25)
    assert circular.to == (
        "All Regulated Entities in the International Financial Services Centres (IFSCs)",
    )
    assert circular.subject == (
        "Adherence to advisories and vulnerability notes issued by the Indian "
        "Computer Emergency Response Team (CERT-In)"
    )
    assert [p.number for p in circular.paragraphs] == ["1", "2", "3", "4"]
    assert circular.in_force == "with immediate effect"
    assert circular.missing == {}


def test_keeps_points_inside_their_paragraph() -> None:
    paragraph = read(CERT_IN).paragraphs[2]
    assert paragraph.lines == (
        "Towards this effect, all REs shall:",
        "a) Put in place a mechanism for the timely receipt of advisories.",
        "b) Assess the applicability of each advisory.",
    )


def test_joins_a_reference_broken_across_lines() -> None:
    text = read(CERT_IN).paragraphs[0].text
    assert "vide circular IFSCA-CSD/MSC/1/2026-DCS dated March 10, 2026." in text


def test_stops_at_the_sign_off() -> None:
    last = read(CERT_IN).paragraphs[-1]
    assert last.text == "This Circular shall come into force with immediate effect."


def test_number_after_a_label_with_a_labelled_date() -> None:
    circular = read("""
        CIRCULAR
        eF.No.: 4598/IFSCA-FSSD/3/2026-FSSD Date: November 04, 2026
        To,
        """)
    assert circular.number == "4598/IFSCA-FSSD/3/2026-FSSD"
    assert circular.date == dt.date(2026, 11, 4)


def test_number_with_a_space_in_it_and_an_ordinal_date() -> None:
    circular = read("""
        CIRCULAR
        IFSCA-PMTS/10/2023-Precious Metals/2026/8          12th November 2026
        To
        """)
    assert circular.number == "IFSCA-PMTS/10/2023-Precious Metals/2026/8"
    assert circular.date == dt.date(2026, 11, 12)


def test_date_on_its_own_labelled_line() -> None:
    circular = read("""
        Circular No. 257/03/2026-GST
        Government of India
        New Delhi, Dated: 26.10.2026
        To,
        """)
    assert circular.number == "257/03/2026-GST"
    assert circular.date == dt.date(2026, 10, 26)


def test_subject_without_a_label_is_the_block_after_the_greeting() -> None:
    circular = read("""
        To

        Bullion Exchange in the International Financial Services Centre (IFSC)

        Dear Sir/Madam

        Format for reporting of non-compliance(s) under the IFSCA (Bullion Market)
        Regulations, 2025

        Reference is drawn to Regulation 31 of the Bullion Market Regulations.

        2. In this regard, the format is provided at Annexure.
        """)
    assert circular.subject == (
        "Format for reporting of non-compliance(s) under the IFSCA (Bullion Market) "
        "Regulations, 2025"
    )


def test_subject_ends_at_a_full_stop_when_no_blank_line_follows() -> None:
    circular = read("""
        Madam/Sir,
        Subject: Guidelines for the handling applications for GST registration – reg.
        It is a bona fide expectation of every person who applies for registration.
        2. Accordingly, the following guidelines are issued.
        """)
    assert circular.subject == (
        "Guidelines for the handling applications for GST registration – reg."
    )
    assert circular.paragraphs[0].text.startswith("It is a bona fide")


def test_an_unnumbered_first_paragraph_is_paragraph_one() -> None:
    circular = read("""
        Sub: Amendment to the Master Circular

        Reference may be drawn to the Circular dated June 05, 2026.

        2. The Authority has received representations from stakeholders.
        3. Based on the representations, the following is decided.
        """)
    assert [p.number for p in circular.paragraphs] == ["1", "2", "3"]
    assert circular.paragraphs[0].text == (
        "Reference may be drawn to the Circular dated June 05, 2026."
    )


def test_numbers_in_brackets() -> None:
    circular = read("""
        Subject: Financial Soundness Criteria.
        (1). Reference may be drawn to the Payment and Settlement Systems Act, 2007.
        (2). In this regard, the Authority specifies the criteria.
        """)
    assert [p.number for p in circular.paragraphs] == ["1", "2"]
    assert circular.paragraphs[1].text == "In this regard, the Authority specifies the criteria."


def test_a_list_inside_a_paragraph_does_not_split_it() -> None:
    circular = read("""
        Sub: Reporting norms
        1. The entities shall report the following.
        2. The report shall contain:
        1. the name of the entity;
        2. the period covered.
        3. This Circular shall come into force with immediate effect.
        """)
    assert [p.number for p in circular.paragraphs] == ["1", "2", "3"]
    assert circular.paragraphs[1].lines[1:] == (
        "1. the name of the entity;",
        "2. the period covered.",
    )


def test_numbered_recipients() -> None:
    circular = read("""
        To,
        1. All the TechFin and Ancillary Service Providers in International Financial Services
        Centres (“IFSC”);
        2. All the Global In-house Centres in IFSC;
        3. All the Book-keeping Service Providers in IFSC.
        Madam / Sir,
        """)
    assert circular.to == (
        "All the TechFin and Ancillary Service Providers in International Financial Services "
        "Centres (“IFSC”)",
        "All the Global In-house Centres in IFSC",
        "All the Book-keeping Service Providers in IFSC",
    )


def test_recipients_split_at_semicolons() -> None:
    circular = read("""
        To,
        All Stock Exchanges in the International Financial Services Centre (IFSC);
        All Clearing Corporations in the IFSC;
        The Depository in the IFSC;
        (Collectively the ‘Market Infrastructure Institutions’)
        Madam/Sir,
        """)
    assert circular.to == (
        "All Stock Exchanges in the International Financial Services Centre (IFSC)",
        "All Clearing Corporations in the IFSC",
        "The Depository in the IFSC",
        "(Collectively the ‘Market Infrastructure Institutions’)",
    )


def test_recipients_one_per_line_rejoin_wrapped_names() -> None:
    circular = read("""
        To,
        All Authorised Payment System Operators (PSOs) in the International Financial
        Services Centre (IFSC)
        All the recognised Depositories in the International Financial Services Centres
        (IFSC)
        Vault Managers in the IFSC
        Subject: Something
        """)
    assert circular.to == (
        "All Authorised Payment System Operators (PSOs) in the International Financial "
        "Services Centre (IFSC)",
        "All the recognised Depositories in the International Financial Services Centres (IFSC)",
        "Vault Managers in the IFSC",
    )


def test_says_why_when_parts_are_missing() -> None:
    # The layout of a framework document, with no "To", no greeting and no label.
    circular = read("""
        CIRCULAR
        F. No. 496/IFSCA/FC/SLF/2022-23/001 August 16, 2022
        All Finance Company / Finance Unit registered in the IFSCs

        Framework for Ship Leasing
        In exercise of the powers conferred by section 12 of the Act.
        2. As per the Finance Company Regulations, a ship lease is a permitted activity.
        """)
    assert circular.number == "496/IFSCA/FC/SLF/2022-23/001"
    assert circular.to == ()
    assert circular.subject is None
    assert [p.number for p in circular.paragraphs] == ["2"]
    assert set(circular.missing) == {"to", "subject", "paragraphs", "in_force"}


def test_never_picks_between_two_in_force_lines() -> None:
    circular = read("""
        Sub: Something
        1. Paragraph 2 shall come into force with immediate effect.
        2. Paragraph 3 shall come into force from April 1, 2027.
        """)
    assert circular.in_force is None
    assert "more than one way" in circular.missing["in_force"]


def test_annexures_are_not_read_as_the_circular() -> None:
    circular = read("""
        Sub: Format for reporting
        1. The format is provided at Annexure.
        2. This Circular shall come into force with immediate effect.
        Yours faithfully
        Annexure-I
        Sub: Report of non-compliance
        1. Name of the entity
        2. Period of reporting
        3. Details of non-compliance
        """)
    assert circular.subject == "Format for reporting"
    assert [p.number for p in circular.paragraphs] == ["1", "2"]


def test_other_ways_a_circular_signs_off() -> None:
    body = """
        Sub: Something
        1. This Circular shall come into force with immediate effect.
        {sign_off}
        Chief General Manager
        2. Not part of the circular.
        """
    for sign_off in ["Your faithfully,", "Sd / -", "Sd/-", "(Officer Name)"]:
        circular = read(body.format(sign_off=sign_off))
        assert [p.number for p in circular.paragraphs] == ["1"], sign_off
