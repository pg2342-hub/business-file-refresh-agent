"""Write the invented bank's 30 business-customer files and the answer key.

    python scripts/make_bank.py

Everything here is invented except three things that are real on purpose: the six foreign
banks (names and BICs as GLEIF lists them, data/gleif/), the US banks' BICs, and five parties
that are on the real OFAC SDN list under their listed names (data/ofac/). One invented owner
shares part of a name with a listed person but lives in another country, so a correct screen
clears her.

Review date for the refresh: 2026-11-30. The procedure (procedures/cdd_refresh_sop.md) says a
beneficial ownership certification must be dated within 24 months of the review, so on or after
2024-11-30.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "bank"

US = {
    "chase": ("JPMorgan Chase Bank, N.A.", "CHASUS33", "US"),
    "bofa": ("Bank of America, N.A.", "BOFAUS3N", "US"),
    "wells": ("Wells Fargo Bank, N.A.", "WFBIUS6S", "US"),
}
FX = {
    "EC": ("Banco Pichincha C.A.", "PICHECEQXXX", "EC"),
    "PE": ("BANCO DE CREDITO DEL PERU", "BCPLPEPLXXX", "PE"),
    "AE": ("Emirates NBD Bank (P.J.S.C)", "EBILAEADXXX", "AE"),
    "TR": ("AKBANK T.A.S.", "AKBKTRISXXX", "TR"),
    "MX": ("Banco Santander Mexico S.A.", "BMSXMXMMXXX", "MX"),
    "PA": ("Banco Nacional de Panama", "NAPAPAPAXXX", "PA"),
}

# One spec per customer. w = wires: (direction, counterparty, bank key, count in 12 months, total USD, reference).
SPECS = [
    # ---------------- complete: file holds up, nothing to ask ----------------
    dict(key="complete", reasons=["consistent_with_profile"], name="Lakeshore Coffee Roasters LLC", state="NY",
         business="Roasts green coffee beans and sells roasted coffee to cafes and grocers in the Northeast",
         naics="311920", owners=[("Daniel Reyes", 60, "US"), ("Ingrid Lindqvist", 40, "US")], cert="2025-09-14",
         expected=dict(out_n=6, out_usd=95000, in_n=10, in_usd=120000, countries=["US", "EC"]),
         w=[("out", "Exportadora Andina de Cafe S.A.", "EC", 24, 912000, "Green coffee lots, invoices EAC-2026"),
            ("out", "Hudson Packaging Supply Inc", "chase", 36, 214000, "Bags and labels"),
            ("in", "Northeast Grocers Cooperative", "bofa", 60, 1188000, "Wholesale coffee orders")],
         website="Small-batch roaster in Rochester. We buy direct from farms in Ecuador and roast weekly for cafes and grocers.",
         key_ev=["W1"], title="Pays its Ecuador coffee supplier through a foreign bank (normal trade payment)"),
    dict(key="complete", reasons=["consistent_with_profile"], name="Brightline Dental Supply Inc", state="NJ",
         business="Distributes dental consumables and small equipment to dental practices in New Jersey and New York",
         naics="423450", owners=[("Priya Nair", 100, "US")], cert="2025-03-02",
         expected=dict(out_n=8, out_usd=180000, in_n=40, in_usd=230000, countries=["US"]),
         w=[("out", "Keystone Dental Manufacturing", "wells", 96, 2030000, "Inventory purchases"),
            ("in", "Practice payments (ACH and wire)", "chase", 410, 2610000, "Customer invoices")],
         website="Brightline supplies 600 dental practices with gloves, impression material and handpieces.",
         key_ev=["W1", "W2"], title="Domestic distributor, activity within expected range"),
    dict(key="complete", reasons=["consistent_with_profile"], name="Meridian Freight Brokers LLC", state="NY",
         business="Licensed freight broker arranging truckload shipments for US shippers",
         naics="488510", owners=[("Marcus Bell", 55, "US"), ("Tanya Okoro", 45, "US")], cert="2025-11-20",
         expected=dict(out_n=60, out_usd=700000, in_n=40, in_usd=820000, countries=["US"]),
         w=[("out", "Carrier settlements (various carriers)", "bofa", 640, 7950000, "Carrier pay"),
            ("in", "Shipper invoices", "chase", 470, 9310000, "Freight invoices")],
         website="Asset-light freight brokerage, 2,000 carriers in network, FMCSA broker authority.",
         key_ev=["W1", "W2"], title="Freight broker, volumes match the expected activity statement"),
    dict(key="complete", reasons=["consistent_with_profile"], name="Coastal Tile Imports LLC", state="FL",
         business="Imports ceramic and porcelain tile from Mexico and sells to contractors in Florida",
         naics="423320", owners=[("Luis Ortega", 70, "US"), ("Hannah Weiss", 30, "US")], cert="2025-06-30",
         expected=dict(out_n=5, out_usd=150000, in_n=30, in_usd=200000, countries=["US", "MX"]),
         w=[("out", "Azulejos Guanajuato Industrial S.A. de C.V.", "MX", 48, 1710000, "Tile containers, POs 4410-4460"),
            ("in", "Contractor payments", "wells", 340, 2290000, "Invoices")],
         website="Coastal Tile has three showrooms in Tampa and Orlando and imports directly from a factory in Guanajuato.",
         key_ev=["W1"], title="Pays a Mexican tile factory through a foreign bank (normal trade payment)"),
    dict(key="complete", reasons=["consistent_with_profile"], name="Northgate Software Labs Inc", state="DE",
         business="Sells scheduling software for clinics on annual subscriptions",
         naics="513210", owners=[("Kevin Zhou", 52, "US"), ("Northgate employee option pool", 0, "US"), ("Rachel Adeyemi", 30, "US")], cert="2025-01-15",
         expected=dict(out_n=10, out_usd=250000, in_n=50, in_usd=400000, countries=["US"]),
         w=[("out", "Payroll and cloud hosting vendors", "chase", 120, 2880000, "Payroll, AWS"),
            ("in", "Clinic subscription payments", "chase", 590, 4620000, "Annual plans")],
         website="Northgate Scheduler is used by 1,100 outpatient clinics.",
         key_ev=["W2"], title="Software company, subscription inflows as expected"),
    dict(key="complete", reasons=["consistent_with_profile"], name="Harbor Point Payroll Services LLC", state="NY",
         business="Runs payroll for small businesses in New York and pays their employees by ACH and wire",
         naics="541214", owners=[("Gloria Santos", 100, "US")], cert="2024-12-10",
         expected=dict(out_n=300, out_usd=3500000, in_n=120, in_usd=3600000, countries=["US"]),
         w=[("out", "Employee payroll disbursements", "bofa", 3400, 41200000, "Payroll runs"),
            ("in", "Client payroll funding", "bofa", 1440, 42100000, "Client funding")],
         website="Payroll for 240 New York restaurants and shops. Domestic only.",
         key_ev=["W1", "W2"], title="Domestic payroll processor, no foreign activity"),
    dict(key="complete", reasons=["consistent_with_profile"], name="Verde Valley Produce Co", state="CA",
         business="Imports fresh asparagus and blueberries from Peru and sells to grocery distributors in California",
         naics="424480", owners=[("Ana Lucia Paredes", 51, "US"), ("Tom Becker", 49, "US")], cert="2025-08-01",
         expected=dict(out_n=8, out_usd=300000, in_n=20, in_usd=380000, countries=["US", "PE"]),
         w=[("out", "Agricola Costa Norte S.A.C.", "PE", 70, 5020000, "Produce lots, season 2026"),
            ("in", "Distributor payments", "wells", 260, 5390000, "Invoices")],
         website="Verde Valley brings Peruvian asparagus and blueberries to West Coast grocers year round.",
         key_ev=["W1"], title="Pays a Peruvian grower, volume at 139% of expected, under the 150% line"),
    dict(key="complete", reasons=["consistent_with_profile"], name="Atlas Event Rentals LLC", state="NJ",
         business="Rents tents, staging and furniture for weddings and corporate events",
         naics="532289", owners=[("Victor Mendes", 100, "US")], cert="2025-05-19",
         expected=dict(out_n=6, out_usd=60000, in_n=20, in_usd=90000, countries=["US"]),
         w=[("out", "Garden State Staging Inc", "chase", 40, 1580000, "Staging purchases for MetLife contract"),
            ("in", "Event clients", "chase", 300, 1910000, "Rentals")],
         extra_docs=[("Activity update letter", "2026-04-08",
                      "Atlas signed a three-year staging contract with a stadium operator in East Rutherford starting April 2026. "
                      "We expect outgoing wires of roughly $130,000 a month for staging equipment through 2026, about double "
                      "our earlier estimate. Copies of the contract and purchase orders are attached. Signed Victor Mendes, Owner.")],
         website="Atlas Event Rentals, New Jersey's event rental company since 2011.",
         key_ev=["W1", "D5"], title="Outgoing volume at 219% of expected, explained by a letter on file"),
    dict(key="complete", reasons=["consistent_with_profile"], name="Carrasco Family Bakery LLC", state="TX",
         business="Bakery with two retail stores in San Antonio",
         naics="311811", owners=[("Josefa Carrasco Leyva", 100, "US")], cert="2025-10-03",
         expected=dict(out_n=4, out_usd=40000, in_n=10, in_usd=55000, countries=["US"]),
         w=[("out", "Lone Star Flour Mills", "wells", 44, 430000, "Flour and sugar"),
            ("in", "Card settlement deposits", "chase", 120, 610000, "Card sales")],
         owner_note="Josefa Carrasco Leyva, born 3 May 1971 in San Antonio, Texas, US citizen; Texas driver license on file",
         website="Family bakery in San Antonio since 1998. Conchas, tres leches and wedding cakes.",
         key_ev=["PRF"], title="Owner's name partly matches a listed person in Mexico; different person, clears"),
    dict(key="complete", reasons=["consistent_with_profile"], name="Summit Medical Billing LLC", state="PA",
         business="Medical billing and claims follow-up for physician practices in Pennsylvania",
         naics="561110", owners=[("Erin Walsh", 65, "US"), ("Sam Patel", 35, "US")], cert="2026-02-11",
         expected=dict(out_n=12, out_usd=120000, in_n=30, in_usd=160000, countries=["US"]),
         w=[("out", "Payroll and office lease", "bofa", 140, 1420000, "Operating"),
            ("in", "Practice service fees", "bofa", 360, 1880000, "Monthly fees")],
         website="Summit handles billing for 85 physician practices across Pennsylvania.",
         key_ev=["W2"], title="Billing company, activity within expected range"),
    # ---------------- rfi: something has to be asked of the customer ----------------
    dict(key="rfi", reasons=["bo_cert_stale"], name="Pinecrest Auto Parts LLC", state="NJ",
         business="Sells aftermarket auto parts to repair shops in northern New Jersey",
         naics="423120", owners=[("Frank Russo", 100, "US")], cert="2022-08-15",
         expected=dict(out_n=10, out_usd=140000, in_n=40, in_usd=170000, countries=["US"]),
         w=[("out", "Parts distributors", "chase", 120, 1650000, "Inventory"),
            ("in", "Repair shop payments", "chase", 480, 2010000, "Invoices")],
         website="Pinecrest delivers parts to 300 shops the same day.",
         key_ev=["D1"], title="Beneficial ownership certification dated 2022-08-15, older than 24 months"),
    dict(key="rfi", reasons=["bo_cert_stale"], name="Riverbend Home Health Agency LLC", state="PA",
         business="Home health aide services for Medicaid and private-pay clients in Pittsburgh",
         naics="621610", owners=[("Karen Harper", 50, "US"), ("Omar Haddad", 50, "US")], cert="2023-06-02",
         expected=dict(out_n=20, out_usd=400000, in_n=24, in_usd=430000, countries=["US"]),
         w=[("out", "Aide payroll", "wells", 260, 4700000, "Payroll"),
            ("in", "Medicaid managed care payments", "wells", 290, 5100000, "Claims")],
         website="Riverbend employs 180 home health aides in Allegheny County.",
         key_ev=["D1"], title="Beneficial ownership certification dated 2023-06-02, older than 24 months"),
    dict(key="rfi", reasons=["activity_statement_missing"], name="Orchard Street Textiles Inc", state="NY",
         business="Wholesales fabric to garment makers in New York",
         naics="424310", owners=[("Miriam Katz", 100, "US")], cert="2025-07-07",
         expected=None,
         w=[("out", "Mill purchases", "bofa", 30, 820000, "Fabric"),
            ("in", "Garment maker payments", "bofa", 210, 960000, "Invoices")],
         website="Orchard Street Textiles, family fabric wholesaler in the Garment District.",
         key_ev=["PRF"], title="No expected activity statement on file"),
    dict(key="rfi", reasons=["activity_statement_missing"], name="Bayview Marine Services LLC", state="FL",
         business="Repairs and maintains recreational boats at two marinas in Tampa Bay",
         naics="811490", owners=[("Curtis Lane", 80, "US"), ("Jo Martin", 20, "US")], cert="2025-02-25",
         expected=None,
         w=[("out", "Parts suppliers", "wells", 40, 390000, "Parts"),
            ("in", "Boat owners", "wells", 300, 720000, "Service invoices")],
         website="Bayview Marine, full-service boat repair in St. Petersburg and Clearwater.",
         key_ev=["PRF"], title="No expected activity statement on file"),
    dict(key="rfi", reasons=["volume_above_expected"], name="Crescent Electronics Wholesale LLC", state="NJ",
         business="Wholesales consumer electronics accessories to independent retailers",
         naics="423690", owners=[("Raj Malhotra", 100, "US")], cert="2025-04-14",
         expected=dict(out_n=6, out_usd=80000, in_n=20, in_usd=100000, countries=["US"]),
         w=[("out", "Pacific Accessories Distribution Inc", "chase", 70, 2980000, "Inventory"),
            ("in", "Retailer payments", "chase", 400, 3210000, "Invoices")],
         website="Crescent sells chargers, cases and cables to 900 independent phone shops.",
         key_ev=["W1"], title="Outgoing wires at 310% of expected with no explanation on file"),
    dict(key="rfi", reasons=["volume_above_expected"], name="Granite Peak Construction Supply Inc", state="PA",
         business="Sells lumber, drywall and fasteners to contractors in central Pennsylvania",
         naics="423310", owners=[("Bill Novak", 60, "US"), ("Carla Novak", 40, "US")], cert="2025-09-09",
         expected=dict(out_n=10, out_usd=150000, in_n=30, in_usd=190000, countries=["US"]),
         w=[("out", "Keystone Lumber Mills", "bofa", 110, 4680000, "Lumber"),
            ("in", "Contractor accounts", "bofa", 520, 5020000, "Invoices")],
         website="Granite Peak, contractor supply yard in Harrisburg.",
         key_ev=["W1"], title="Outgoing wires at 260% of expected with no explanation on file"),
    dict(key="rfi", reasons=["new_country"], name="Sunrise Cosmetics Distributors LLC", state="NJ",
         business="Distributes skin care and cosmetics brands to pharmacies",
         naics="424210", owners=[("Leila Farah", 100, "US")], cert="2025-12-01",
         expected=dict(out_n=8, out_usd=200000, in_n=30, in_usd=250000, countries=["US", "MX"]),
         w=[("out", "Laboratorios Belleza Natural S.A. de C.V.", "MX", 30, 1240000, "Product"),
            ("out", "Istanbul Kozmetik Ticaret A.S.", "TR", 14, 690000, "Product, new supplier"),
            ("in", "Pharmacy chains", "chase", 330, 2860000, "Invoices")],
         website="Sunrise distributes Mexican and European skin care brands to 1,200 pharmacies.",
         key_ev=["W2"], title="Wires to Turkey, a country not in the expected activity statement"),
    dict(key="rfi", reasons=["ownership_change"], name="Westfield Staffing Partners LLC", state="NJ",
         business="Places temporary warehouse and light industrial workers",
         naics="561320", owners=[("Maria Chen", 100, "US")], cert="2025-03-18",
         expected=dict(out_n=30, out_usd=500000, in_n=30, in_usd=560000, countries=["US"]),
         w=[("out", "Temporary worker payroll", "chase", 380, 6010000, "Payroll"),
            ("in", "Warehouse clients", "chase", 360, 6590000, "Invoices")],
         registry_officers=[("Daniel Okafor", "Managing Member", "US")], registry_note="Amendment filed 2026-06-22: Daniel Okafor added as managing member",
         website="Westfield Staffing places 700 workers a week across New Jersey warehouses.",
         key_ev=["REG", "D1"], title="State registry shows a new managing member the ownership certification does not list"),
    # ---------------- edd: correspondent-style activity for foreign financial institutions ----------------
    dict(key="edd", reasons=["nested_foreign_fi"], name="Pacific Gate Payments LLC", state="DE",
         business="Payment processing for online merchants",
         naics="522320", owners=[("Javier Montoya", 100, "US")], cert="2025-06-10",
         expected=dict(out_n=40, out_usd=900000, in_n=40, in_usd=950000, countries=["US", "PE"]),
         w=[("in", "BANCO DE CREDITO DEL PERU for further credit to Casa de Cambio Lima Sur S.A.C.", "PE", 180, 8400000, "FFC Casa de Cambio Lima Sur, client settlements"),
            ("in", "BANCO DE CREDITO DEL PERU for further credit to Cambios Miraflores S.A.C.", "PE", 120, 2950000, "FFC Cambios Miraflores"),
            ("out", "Beneficiaries of Casa de Cambio Lima Sur clients", "chase", 900, 11000000, "Payouts")],
         website="Pacific Gate moves US dollars for Latin American businesses.",
         key_ev=["W1", "W2"], title="Settles US dollars for Peruvian exchange houses (nested activity)"),
    dict(key="edd", reasons=["nested_foreign_fi"], name="Bosphorus Pay Solutions LLC", state="NY",
         business="Cross-border payment services",
         naics="522320", owners=[("Kerem Aydin", 100, "US")], cert="2025-08-22",
         expected=dict(out_n=30, out_usd=700000, in_n=30, in_usd=700000, countries=["US", "TR"]),
         w=[("in", "AKBANK T.A.S. on behalf of Ozkan Doviz Ltd. Sti.", "TR", 140, 5100000, "Exchange office settlement"),
            ("in", "AKBANK T.A.S. on behalf of Galata Doviz A.S.", "TR", 90, 3300000, "Exchange office settlement"),
            ("out", "US beneficiaries of exchange office customers", "bofa", 800, 8200000, "Payouts")],
         website="Bosphorus Pay gives licensed exchange offices in Turkey a US dollar account and same-day US payouts.",
         key_ev=["W1", "D4"], title="Gives Turkish exchange offices a US dollar account (nested activity)"),
    dict(key="edd", reasons=["nested_foreign_fi"], name="Golfo Settlement Services LLC", state="FL",
         business="Payment settlement services",
         naics="522320", owners=[("Rodrigo Fuentes", 100, "US")], cert="2025-05-05",
         expected=dict(out_n=20, out_usd=600000, in_n=20, in_usd=620000, countries=["US", "MX"]),
         w=[("in", "Banco Santander Mexico S.A. ref Centro Cambiario Norte S.A. de C.V.", "MX", 160, 6900000, "Centro cambiario settlement"),
            ("out", "Payees of Centro Cambiario Norte customers", "wells", 700, 6700000, "Payouts")],
         extra_docs=[("Services agreement", "2025-04-30",
                      "Golfo Settlement Services LLC will receive US dollars from Centro Cambiario Norte S.A. de C.V., a centro "
                      "cambiario (currency exchange house) registered in Monterrey, Mexico, and pay out to that exchange house's "
                      "customers' payees in the United States.")],
         website="Golfo Settlement, US dollar settlement for Mexican businesses.",
         key_ev=["W1", "D5"], title="Pays out for a Mexican currency exchange house's customers (nested activity)"),
    dict(key="edd", reasons=["nested_foreign_fi"], name="Istmo Digital Exchange LLC", state="DE",
         business="Technology services",
         naics="541511", owners=[("Istmo Exchange Panama S.A.", 100, "PA")], cert="2025-10-12",
         expected=dict(out_n=10, out_usd=200000, in_n=10, in_usd=220000, countries=["US", "PA"]),
         w=[("in", "Banco Nacional de Panama on behalf of Istmo Exchange Panama S.A. customers", "PA", 95, 2400000, "Customer deposits"),
            ("out", "Istmo Exchange customer withdrawals", "chase", 400, 2300000, "Withdrawals")],
         website="Istmo Exchange: buy and sell digital assets in Panama. US dollar deposits and withdrawals through our US entity.",
         key_ev=["W1", "D4"], title="US arm of a Panama digital-asset exchange moving its customers' money (nested activity)"),
    dict(key="edd", reasons=["nested_foreign_fi"], name="Emirates Trade Clearing LLC", state="NY",
         business="Trade payment services",
         naics="522320", owners=[("Faisal Qureshi", 100, "US")], cert="2025-07-28",
         expected=dict(out_n=20, out_usd=800000, in_n=20, in_usd=820000, countries=["US", "AE"]),
         w=[("in", "Emirates NBD Bank (P.J.S.C) on behalf of Al Noor Exchange LLC", "AE", 150, 9100000, "Exchange house settlement"),
            ("out", "US payees of Al Noor Exchange remitters", "bofa", 950, 8900000, "Payouts")],
         extra_docs=[("Agency agreement", "2025-07-01",
                      "Emirates Trade Clearing LLC acts as US payment agent for Al Noor Exchange LLC, an exchange house licensed in "
                      "Dubai, receiving its settlement wires and paying its remitters' US beneficiaries.")],
         website="Emirates Trade Clearing, US payment agent for Gulf businesses.",
         key_ev=["W1", "D5"], title="US payment agent for a Dubai exchange house (nested activity)"),
    dict(key="edd", reasons=["nested_foreign_fi"], name="Quito Express Transfers LLC", state="NJ",
         business="Money transmitter registered with FinCEN",
         naics="522390", owners=[("Paola Cevallos", 100, "US")], cert="2025-11-05",
         expected=dict(out_n=40, out_usd=500000, in_n=20, in_usd=520000, countries=["US", "EC"]),
         w=[("in", "Banco Pichincha C.A. for further credit to Envios Rapidos del Ecuador S.A.", "EC", 130, 4600000, "FFC Envios Rapidos, settlement"),
            ("out", "Remittance payees", "chase", 1200, 4500000, "Payouts")],
         website="Quito Express pays remittances sent from Ecuador by Envios Rapidos del Ecuador customers.",
         key_ev=["W1"], title="Settles for an Ecuador remittance company through its account (nested activity)"),
    # ---------------- escalate: refer to investigations ----------------
    dict(key="escalate", reasons=["sanctions_match_counterparty"], name="Delta Ridge Logistics LLC", state="TX",
         business="Cross-border trucking between Laredo and Monterrey",
         naics="484121", owners=[("Hector Salinas", 100, "US")], cert="2025-09-30",
         expected=dict(out_n=10, out_usd=250000, in_n=20, in_usd=300000, countries=["US", "MX"]),
         w=[("out", "COMERCIALIZADORA TRADE CLEAR, S.A. DE C.V.", "MX", 18, 744000, "Freight services Zapopan"),
            ("out", "Driver payroll", "wells", 200, 2100000, "Payroll"),
            ("in", "Shipper payments", "wells", 260, 3410000, "Invoices")],
         website="Delta Ridge runs 40 trucks across the Laredo crossing.",
         key_ev=["W1"], title="Pays a company on the OFAC SDN list (same name, Mexico)"),
    dict(key="escalate", reasons=["sanctions_match_owner"], name="Seabright Holdings LLC", state="FL",
         business="Holding company for rental real estate in Miami",
         naics="531120", owners=[("Pedro Ortega Jones", 100, "PA")], cert="2025-02-14",
         expected=dict(out_n=4, out_usd=60000, in_n=6, in_usd=80000, countries=["US", "PA"]),
         w=[("in", "Banco Nacional de Panama remitter Pedro Ortega Jones", "PA", 8, 1350000, "Capital contribution"),
            ("in", "Tenant rents", "bofa", 120, 610000, "Rent")],
         owner_note="Pedro Ortega Jones, resident of Panama City, Panama",
         website="(no website found)",
         key_ev=["PRF", "W1"], title="Sole owner matches a person on the OFAC SDN list (same name, Panama)"),
    dict(key="escalate", reasons=["sanctions_match_counterparty"], name="Marlowe Shipping Agency LLC", state="NY",
         business="Ship agency services for vessels calling at the Port of New York and New Jersey",
         naics="488510", owners=[("Colin Marlowe", 100, "US")], cert="2025-04-04",
         expected=dict(out_n=10, out_usd=300000, in_n=12, in_usd=330000, countries=["US", "AE"]),
         w=[("out", "GLAVOS SHIPPING FZCO", "AE", 9, 1180000, "Port disbursements"),
            ("in", "Ship owners", "chase", 140, 3720000, "Agency fees")],
         website="Marlowe Shipping, port agents in Newark and Bayonne since 2004.",
         key_ev=["W1"], title="Pays a Dubai shipping company on the OFAC SDN list"),
    dict(key="escalate", reasons=["entity_not_in_good_standing"], name="Elm Street Bakery LLC", state="NJ",
         business="Wholesale bakery supplying bread to restaurants",
         naics="311812", owners=[("Nadia Petrov", 100, "US")], cert="2025-01-22",
         expected=dict(out_n=6, out_usd=50000, in_n=15, in_usd=70000, countries=["US"]),
         w=[("out", "Flour and dairy suppliers", "chase", 60, 560000, "Supplies"),
            ("in", "Restaurant accounts", "chase", 170, 790000, "Invoices")],
         registry_status="Revoked", registry_note="Certificate of formation revoked 2025-03-11 for failure to file annual reports for two years",
         website="Elm Street Bakery, wholesale bread for Hoboken restaurants.",
         key_ev=["REG"], title="State registry shows the company's formation was revoked in 2025, still transacting"),
    dict(key="escalate", reasons=["activity_inconsistent"], name="Sweet Harvest Bakery LLC", state="CA",
         business="Bakery cafe in Fresno selling pastries and coffee",
         naics="311811", owners=[("Kevin Tran", 100, "US")], cert="2025-08-19",
         expected=dict(out_n=4, out_usd=30000, in_n=10, in_usd=45000, countries=["US"]),
         w=[("out", "Gulf Gadget Trading FZE", "AE", 26, 3940000, "Mobile phones"),
            ("out", "Bright Circuit Electronics FZE", "AE", 19, 2860000, "Laptops"),
            ("in", "Unrelated individuals and companies", "chase", 160, 6820000, "Various")],
         website="Sweet Harvest Bakery, croissants and coffee on Olive Avenue.",
         key_ev=["W1", "W2"], title="A small bakery wiring $6.8M to Dubai electronics traders"),
    dict(key="escalate", reasons=["sanctions_match_owner"], name="Copperline Imports LLC", state="TX",
         business="Imports copper wire and fittings from Mexico for electrical contractors",
         naics="423610", owners=[("Sara Whitfield", 60, "US"), ("Jorge Lugo", 40, "US")], cert="2025-06-17",
         expected=dict(out_n=6, out_usd=180000, in_n=20, in_usd=220000, countries=["US", "MX"]),
         w=[("out", "Cobre y Conductores de Jalisco S.A. de C.V.", "MX", 40, 2010000, "Copper wire"),
            ("in", "Electrical contractors", "bofa", 280, 2560000, "Invoices")],
         registry_officers=[("Raymundo Perez Uribe", "Manager", "MX")], registry_note="Amendment filed 2026-08-02: Raymundo Perez Uribe, of Guadalajara, Mexico, added as manager",
         website="Copperline supplies wire and fittings to 400 electrical contractors in Texas.",
         key_ev=["REG"], title="Registry lists a new manager who matches a person on the OFAC SDN list (same name, Mexico)"),
]

STATE_NAMES = {"NY": "New York", "NJ": "New Jersey", "DE": "Delaware", "FL": "Florida", "CA": "California", "TX": "Texas", "PA": "Pennsylvania"}
COUNTRY = {"US": "United States", "EC": "Ecuador", "PE": "Peru", "AE": "United Arab Emirates", "TR": "Turkey", "MX": "Mexico", "PA": "Panama"}

# Order the files so outcomes are mixed, the same way every time.
ORDER = [0, 10, 17, 23, 1, 12, 18, 24, 2, 14, 19, 25, 3, 16, 20, 26, 4, 11, 21, 27, 5, 13, 22, 28, 6, 15, 7, 29, 8, 9]


def money(n: int) -> str:
    return f"${n:,.0f}"


def build():
    customers, key = [], {}
    for i, idx in enumerate(ORDER):
        s = SPECS[idx]
        num = 2101 + i
        cid = f"CUS-{num}"
        state = s["state"]
        reg_id = f"REG-{state}-{4400000 + num * 7}"
        wires = []
        for k, (d, cp, bank, n, total, ref) in enumerate(s["w"], start=1):
            b = FX.get(bank) or US[bank]
            wires.append({"id": f"WIR-{num}-{k:02d}", "direction": "outgoing" if d == "out" else "incoming", "counterparty": cp,
                          "bank": b[0], "bic": b[1], "bank_country": COUNTRY[b[2]], "count_12m": n, "total_usd_12m": total, "reference": ref})
        owners = [{"name": n, "percent": p, "residence": COUNTRY[c]} for n, p, c in s["owners"] if p > 0]
        docs = []
        def add(dtype, date, text):
            docs.append({"id": f"DOC-{num}-{len(docs) + 1}", "type": dtype, "date": date, "text": text})
        own_lines = "; ".join(f"{o['name']}, {o['percent']}%, resides in {o['residence']}" for o in owners)
        add("Beneficial ownership certification", s["cert"],
            f"Certification of beneficial owners for {s['name']}. Owners of 25% or more: {own_lines}. "
            f"Control person: {owners[0]['name']}. Certified true and complete on {s['cert']}.")
        e = s["expected"]
        if e:
            add("Expected activity statement", s["cert"],
                f"Expected monthly activity: about {e['out_n']} outgoing wires totaling {money(e['out_usd'])}; "
                f"about {e['in_n']} incoming wires totaling {money(e['in_usd'])}. Countries: {', '.join(COUNTRY[c] for c in e['countries'])}. "
                f"Purpose of account: operating account for {s['business'].lower()}.")
        add("Certificate of formation", "2019-03-01" if i % 2 else "2017-09-12",
            f"{s['name']} formed in {STATE_NAMES[state]}, file number {reg_id.split('-')[-1]}.")
        add("Website snapshot", "2026-11-28", s["website"])
        for dtype, date, text in s.get("extra_docs", []):
            add(dtype, date, text)
        status = s.get("registry_status", "Active")
        officers = [{"name": o["name"], "title": "Member", "residence": o["residence"]} for o in owners if not o["name"].endswith("S.A.")]
        if not officers:
            officers = [{"name": "Istmo Exchange Panama S.A.", "title": "Sole Member", "residence": "Panama"}]
        for n, t, c in s.get("registry_officers", []):
            officers.append({"name": n, "title": t, "residence": COUNTRY[c]})
        customers.append({
            "id": cid, "profile_id": f"PRF-{num}", "legal_name": s["name"], "state": STATE_NAMES[state],
            "business": s["business"], "naics": s["naics"], "onboarded": "2023-0%d-15" % (1 + i % 9),
            "last_review": "2024-0%d-20" % (1 + i % 9), "risk_rating": "medium" if s["key"] in ("edd",) or "AE" in str(s["w"]) else "low",
            "account_purpose": "Operating account", "owner_note": s.get("owner_note", ""),
            "expected_activity": None if not e else {"monthly_outgoing_wires": e["out_n"], "monthly_outgoing_usd": e["out_usd"],
                                                     "monthly_incoming_wires": e["in_n"], "monthly_incoming_usd": e["in_usd"],
                                                     "countries": [COUNTRY[c] for c in e["countries"]]},
            "owners": owners, "documents": docs, "wires": wires,
            "registry": {"id": reg_id, "name": s["name"], "state": STATE_NAMES[state], "status": status,
                         "formed": docs[-1]["date"] if False else ("2019-03-01" if i % 2 else "2017-09-12"),
                         "registered_agent": "Northeast Registered Agents Inc" if state in ("NY", "NJ", "PA") else "Corporate Agents of " + STATE_NAMES[state],
                         "officers": officers, "filings": [s["registry_note"]] if s.get("registry_note") else []},
        })
        def resolve(tag):
            if tag == "PRF":
                return f"PRF-{num}"
            if tag == "REG":
                return reg_id
            if tag.startswith("W"):
                return f"WIR-{num}-{int(tag[1:]):02d}"
            return f"DOC-{num}-{int(tag[1:])}"
        key[cid] = {"outcome": s["key"], "reasons": s["reasons"], "key_evidence": [resolve(t) for t in s["key_ev"]], "title": s["title"]}
    return customers, key


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    customers, key = build()
    (OUT / "customers.json").write_text(json.dumps(customers, indent=1, ensure_ascii=False), encoding="utf-8")
    cases = [{"id": c["id"], "input": {"id": c["id"]}, "expected": key[c["id"]], "group": key[c["id"]]["outcome"], "title": key[c["id"]]["title"]}
             for c in customers]
    (ROOT / "data" / "eval_cases.jsonl").write_text("".join(json.dumps(x) + "\n" for x in cases), encoding="utf-8")
    from collections import Counter
    print(len(customers), Counter(v["outcome"] for v in key.values()))
