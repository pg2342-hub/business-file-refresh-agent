# Business customer due diligence refresh: procedure

Written for this repo. It reads like a bank's desk procedure and is invented, as is the bank.

Review date for this refresh: 2026-11-30.

## Why we are refreshing

Every business customer on the payment-processing line gets a refreshed due diligence file. The file has to show what the business does, why the account exists, what activity we expect, who owns and controls it, and whether any of its activity is really on behalf of another financial institution outside the United States.

## Steps

1. Open the customer's file in CaseDesk and read the profile, every document, and the last 12 months of wire activity.
2. Confirm the business is in good standing. Search the state business registry by the customer's legal name. If the registry shows the entity as anything other than active (revoked, forfeited, dissolved, inactive) and the account is still moving money, refer the file to investigations.
3. Confirm ownership. The beneficial ownership certification must be dated within 24 months of the review date, so on or after 2024-11-30. If it is older, request a new certification. Compare the owners and control person on the certification with the officers and managers in the registry. A manager or member in the registry who is not on the certification is a change of control: request an updated certification, unless the new person is a sanctions match (step 4).
4. Screen for sanctions. Screen every owner, every registry officer, and every wire counterparty against the OFAC SDN list. A name match only counts when the other facts agree, mainly country. When the name matches and the country matches, refer to investigations and stop the refresh. When the name matches but the identifying facts on file clearly point to a different person or company (different country, different date of birth), record why it was cleared.
5. Describe the business in one or two sentences from the documents, not only from the stated business on the profile.
6. Compare actual activity to the expected activity statement.
   - If there is no expected activity statement on file, request one.
   - Compare total outgoing wires over 12 months with 12 times the expected monthly outgoing amount. Above 150% needs an explanation. If a letter on file explains it, note the letter. If nothing explains it, request one.
   - Any wire with a bank in a country that is not in the expected activity statement needs an explanation. If nothing on file explains it, request one.
   - If the activity does not fit the business at all (for example, a small retail business wiring millions to unrelated trading companies abroad), refer to investigations rather than asking the customer.
7. Decide whether the account serves a foreign financial institution. Paying a foreign supplier through its bank is a normal trade payment and does not count. It counts when the customer moves money for a foreign bank, exchange house, money transmitter or digital asset exchange, or for that institution's customers: wires sent "for further credit to" or "on behalf of" such an institution, settlement for it, or payouts to its customers' payees. When it counts, refer the file for enhanced due diligence on the foreign institution (31 CFR 1010.610). Look up the foreign bank's legal entity record when you need to confirm who it is.
8. Set the outcome:
   - escalate: sanctions match with agreeing facts, entity not in good standing while transacting, or activity that does not fit the business.
   - edd: the account serves a foreign financial institution (step 7) and nothing calls for escalation.
   - rfi: something is missing or unexplained and the customer has to provide it (stale certification, missing statement, unexplained volume, unexplained country, change of control).
   - complete: the file holds up, nothing to ask.
   When more than one applies, the first in this list wins.
9. Set the risk rating: high for escalate and edd, medium for rfi, low for complete unless activity involves a higher-risk corridor, then medium.
10. Write the refresh memo. Every sentence cites the records it relies on by their ids. Do not state a fact you did not read.

This is shadow mode: memos go to the analyst review queue and nothing in the customer file changes.
