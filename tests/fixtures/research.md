# Research: Petsit

_15 Dec 2026, Claude, confidence: medium_

## 1. Problem and user
- Pet owners in Indian metros who travel for two to five days and cannot take their dog or cat with them.
- The job: find someone trustworthy to feed, walk and check on the pet at home, and see proof that it happened.
- Today they ask neighbours or relatives on WhatsApp, or pay a boarding kennel, which stresses older pets and costs more.

## 2. Evidence of demand
| Evidence | Source (URL / interview) | What it shows | Strength |
|---|---|---|---|
| Thread asking for a trusted sitter while travelling | https://example.com/forum/thread-1 | Owners ask strangers for referrals | medium |
| Interview with an owner who used a kennel | docs/interviews/2026-12-14-owner-a.md | Kennel stress, wants home visits | medium |

## 3. Alternatives
| Alternative (incl. spreadsheet / do nothing) | Who uses it | Price | Strength | Weakness we could exploit | Source |
|---|---|---|---|---|---|
| Ask a neighbour on WhatsApp (do nothing) | most owners | free | trust | unreliable, no proof | interview |
| Rover | US/UK owners | per visit | big supply | not in India | https://www.rover.com |
| Local boarding kennel | busy owners | per night | always open | stressful for pets | https://example.com/kennels |

## 6. Riskiest assumptions
| Assumption | Why it could be false | Cheapest test | Pass condition |
|---|---|---|---|
| Owners will let a stranger into their home | Trust is low | Landing page with a waitlist | 50 signups in two weeks |
| Sitters can be found in each area | Supply is thin | Post in two college groups | 10 sitters apply |
| Owners pay more than for a kennel | Kennels are cheap | Concierge version for 5 owners | 3 pay the asked price |

## 7. Critique (the case against)
| Objection | Evidence for it | Our answer, or still open |
|---|---|---|
| Trust and liability kill home visits | insurance is rare in India | still open: test with the landing page before building payments |

## 8. Recommendation
- **Go** for a small test: the landing page and concierge version first, no app yet.
- Proposed v1: book a home visit and get a photo update.
- Out of v1: payments in app, ratings, insurance.
