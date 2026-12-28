# Simulation results

Ten mock visits on 2030-05-14. C01 through C08 are the eight required cases.

| Case | Input | Result | Handoff | Reason |
|---|---|---|---|---|
| C01 | Presses 7 | `wrong_key` | normal | Key was outside the 1, 2, or 3 menu, so the booking is unconfirmed. |
| C02 | Does not answer | `no_answer` | normal | No answer was received, so the booking needs follow-up. |
| C03 | Confirms, then says nobody will be home | `unavailable` | normal | Customer said nobody would be home for the visit. |
| C04 | Asks for sometime after lunch | `clarify` | normal | An appliance problem, landmark, or exact slot is missing. |
| C05 | Requests a full 11:00 slot | `slot_full` | normal | No technician is free at 11:00. The original slot is held. |
| C06 | Reports a burning smell | `urgent_review` | urgent | Customer indicated a possible appliance hazard. |
| C07 | Asks for the full repair price | `faq_review` | normal | The FAQ and price list did not cover the question. |
| C08 | Asks to stop calling | `opt_out` | normal | Customer withdrew consent for future calls. |
| C09 | Confirms in Hindi and asks the inspection fee | `confirm` | None | Customer confirmed the existing slot and provided complete details. |
| C10 | Cancels with 2 | `cancel` | None | Customer selected cancellation. |

## Technician schedule

| Technician | Local start | Customer | Status |
|---|---|---|---|
| Asha | 09:00 | M01 | `held` |
| Asha | 11:00 | M02 | `held` |
| Asha | 14:00 | W01 | `waitlist_offer` |
| Asha | 16:00 | M04 | `held` |
| Kabir | 09:00 | M05 | `held` |
| Kabir | 11:00 | M06 | `held` |
| Kabir | 14:00 | M07 | `held` |
| Neha | 09:00 | M08 | `held` |
| Neha | 11:00 | M09 | `confirmed` |
| Neha | 14:00 | W02 | `waitlist_offer` |

A held row blocks the slot but is not ready for dispatch. A waitlist offer needs acceptance. The remaining waiting customers W03 and W04 are still queued.
