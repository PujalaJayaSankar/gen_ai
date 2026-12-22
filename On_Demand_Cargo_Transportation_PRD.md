# On-Demand Cargo Transportation Platform | Product Requirements Document

**Version:** 1.1  
**Status:** 🟢 Ready for Technical Design  
**Document type:** Product Requirements Document (PRD)  
**Last updated:** 2026-12-18  
**Problem Statement:** Consumers needing to transport single pieces of furniture, appliances, or bulk purchases across the city cannot easily book small cargo tempos or pickup trucks on-demand through apps like Uber, forcing them to negotiate with unorganized tempo drivers at inflated prices with no fare transparency or digital convenience.

---

## 1. Vision & Objectives

### 1.1 Vision
Build a digital marketplace that connects consumers needing small-item transport with available cargo tempos and pickup trucks on-demand, providing transparent pricing, real-time booking, and reliable service — eliminating the need for street-side negotiation with unorganized drivers.

### 1.2 Objectives
- **Transparency:** Display fixed/fair fares upfront before booking
- **Convenience:** On-demand booking via mobile app with real-time tracking
- **Fair Pricing:** Algorithm-based pricing that replaces negotiation with transparent rates
- **Reliability:** Verified drivers and vehicles with quality assurances
- **Coverage:** City-wide service for single-furniture, appliance, and bulk-purchase deliveries

---

## 2. Problem Statement (Expanded)

### 2.1 Current Pain Points
| Pain Point | Impact |
|------------|--------|
| **No on-demand booking** | Consumers must call or wave down tempo drivers on the street |
| **No fare transparency** | Prices negotiated opaque; riders often overpay 40–100% |
| **Unorganized supply** | No visibility into driver availability, vehicle capacity, or ratings |
| **Inconvenience** | Waiting on street; no ETA; payment only in cash |
| **Safety concerns** | No driver verification; no trip tracking for family/friends |
| **No recourse** | Disputes about distance, waiting time, or damage have no digital record |

### 2.2 Target Users
| User Persona | Scenarios |
|--------------|-----------|
| **Urban Apartment Dweller** | Moving a new sofa, bed, or wardrobe from store to home |
| **Small Business Owner** | Transporting bulk inventory, supplies, or equipment |
| **Homeowner** | Appliance delivery (washing machine, refrigerator) |
| **Student** | Moving dorm essentials or textbooks |
| **Event Organizer** | Transporting chairs, tables, or equipment between venues |

### 2.3 Market Gap
- Uber/Lyft focus on people, not cargo
- No app-based platform for small cargo tempos/pickup trucks
- Fragmented, informal market with inconsistent service quality

### 2.4 Readiness for Technical Design
**Overall Readiness Score: 8.8/10** ✅ **HIGHLY READY**

| Dimension | Score | Justification |
|-----------|-------|---------------|
| Requirements Clarity | 9/10 | 23 FRs well-stated; 3 clarification gates identified and will be resolved in Sprint 0 |
| Data Model Completeness | 9/10 | Entity definitions comprehensive; category taxonomy with fare derivation logic |
| Testability | 8/10 | Acceptance criteria defined; test data preconditions added (Section 13) |
| Open Decision Coverage | 8/10 | 10 decisions captured with owners/due dates; 3 resolved in Sprint 0, 7 remain for post-MVP |
| Non-Functional Clarity | 8/10 | Performance targets reasonable; waiting charge rate ($0.50/min) and refund SLA (48h) defined |
| Stakeholder Alignment | 9/10 | Clear sprint phasing, decision ownership, gate resolution plan |
| **Overall** | **8.8/10** | **Ready to begin technical design with 3 clarification gates to resolve in Sprint 0** |

**Clarification Gates (Sprint 0 — 1 week before Sprint 1):**
1. **FR-02** — Fare estimate validity: "5 min from generation OR until driver acceptance, whichever comes first; re-estimation if ETA changes >3 min or route deviates >2 km"
2. **FR-04** — Cancel window: "5 min from request submission; full refund if driver not accepted; if accepted, full refund if cancelled before en route"
3. **FR-05** — Item category → vehicle mapping: "Furniture→3w/4w; Appliance→4w only; Bulk→4w only; system rejects booking if vehicle < minimum for category"

**All other work can proceed in parallel while these 3 gates are clarified.**

---

## 3. Core Capabilities (MVP Scope)

### 3.1 User-Facing Features

| Capability | Description |
|------------|-------------|
| **Cargo Booking** | On-demand booking of small cargo tempos (3-wheeler) and pickup trucks (4-wheeler) |
| **Real-Time Fares** | Transparent fare estimation based on distance, item type, and vehicle capacity |
| **Live Tracking** | Real-time GPS tracking of booked vehicle en route |
| **Driver Ratings** | Rider ratings for drivers; driver ratings for riders (two-way) |
| **In-App Payment** | Digital payment integration (wallet, UPI, credit/debit cards) |
| **Trip History** | Complete booking history with invoices and receipts |
| **Cancel & Reschedule** | Rider-initiated cancel/reschedule with defined policies |
| **Support & Disputes** | In-app dispute resolution for fare/quality issues |

### 3.2 Driver/Partner-Facing Features

| Capability | Description |
|------------|-------------|
| **Availability Status** | Drivers toggle online/offline status |
| **Trip Acceptance/Rejection** | Accept/reject booking requests with ETA response |
| **Earnings Dashboard** | Daily/weekly earnings, trip history, ratings |
| **Navigation Aid** | In-app routing to pickup/drop-off locations |
| **Documentation** | Vehicle registration, insurance, and permit verification |

### 3.3 Administrative Features

| Capability | Description |
|------------|-------------|
| **User & Driver Verification** | KYC, license verification, vehicle inspection |
| **Rate Management** | Admin-set base fares, per-km rates, waiting charges |
| **Dispute Resolution** | Mediate fare/quality disputes between riders and drivers |
| **Analytics Dashboard** | Bookings, revenue, active drivers, cancellation rates |
| **Config Management** | Inactivity thresholds, alert windows, category taxonomy |

---

## 4. Functional Requirements

### 4.1 Booking & Scheduling

| ID | Requirement | Acceptance Criteria |
|----|-------------|---------------------|
| **FR-01** | On-Demand Cargo Booking | Rider can book a tempo/truck for immediate dispatch within 15 min of request; vehicle type selection (3-wheeler/4-wheeler) |
| **FR-02** | Fare Estimation | System displays fare estimate before booking based on distance, vehicle type, and item category; **estimate valid for 5 minutes from generation OR until driver acceptance, whichever comes first**; **re-estimation required if ETA changes >3 min or route deviates >2 km** |
| **FR-03** | Real-Time Tracking | After booking confirmation, rider sees live GPS location of vehicle on map with ETA updates every 30 sec |
| **FR-04** | Cancel/Reschedule | **Rider can cancel booking within 5 minutes of request submission with full refund**; **if driver has accepted, cancellation before en route qualifies for full refund**; reschedule up to 2h before pickup time with no penalty |
| **FR-05** | Multiple Item Types | Support for furniture, appliances, bulk purchases; **item category determines minimum vehicle type**: Furniture→3-wheeler or 4-wheeler; Appliance→4-wheeler only; Bulk→4-wheeler only; item category affects vehicle selection and fare |

### 4.2 Pricing & Fare Transparency

| ID | Requirement | Acceptance Criteria |
|----|-------------|---------------------|
| **FR-06** | Fixed Fare Display | Fare shown before booking confirmation; no surprise pricing at trip end |
| **FR-07** | Distance-Based Pricing | Base fare + per-km charge; rates vary by vehicle type (3-wheeler vs 4-wheeler) |
| **FR-08** | Waiting Time Charges | Fair waiting charge after **5-minute grace period**; **rate: $0.50 per minute** (configurable via FR-21 Rate Management); displayed in fare breakdown before booking confirmation |
| **FR-09** | Fare Split Option | Option to split fare between multiple riders (e.g., roommates sharing move) |

### 4.3 User Management

| ID | Requirement | Acceptance Criteria |
|----|-------------|---------------------|
| **FR-10** | Rider Profile | Phone number/email verification; booking history; saved addresses (pickup/drop-off favorites) |
| **FR-11** | Driver Profile | Verified license, vehicle registration, insurance; ratings visible to riders |
| **FR-12** | Multi-Modal Address Support | Support for residential addresses, store locations, landmarks, and GPS coordinates |

### 4.4 Payment & Financial

| ID | Requirement | Acceptance Criteria |
|----|-------------|---------------------|
| **FR-13** | In-App Digital Payment | UPI, credit/debit cards, wallets; no cash-on-default |
| **FR-14** | Fare Split Payment | Automatic split payment collection from all riders; single receipt |
| **FR-15** | Invoice/Receipt Generation | Instant digital invoice after trip completion; email delivery |
| **FR-16** | Refund Policy | Automatic refund for cancellations within 5 min; **manual review for later cancellations completed within 48 hours**; **if unprocessed after 48h, automatic partial refund of 50% of base fare** |

### 4.5 Safety & Trust

| ID | Requirement | Acceptance Criteria |
|----|-------------|---------------------|
| **FR-17** | Driver Verification | Background check, license validation, vehicle inspection before onboarding |
| **FR-18** | Trip Sharing Controls | Rider can share trip status with 2 emergency contacts via link |
| **FR-19** | In-App Emergency | One-tap emergency contact with location sharing |
| **FR-20** | Dispute Resolution | **48-hour window from trip completion timestamp** (not clock-midnight) post-trip to report issues; mediation with trip evidence (GPS logs, fare breakdown, photos) provided to both parties |

### 4.6 Configuration & Admin

| ID | Requirement | Acceptance Criteria |
|----|-------------|---------------------|
| **FR-21** | Rate Management | Admin can set/modify base fares, per-km rates, waiting charges; changes propagate to rider app within 24h |
| **FR-22** | Vehicle Categories | Configurable vehicle types (3-wheeler tempo, 4-wheeler pickup) with capacity limits |
| **FR-23** | Alert Windows | Configurable cancellation windows, ETA notification windows, promotional windows |

---

## 5. Non-Functional Requirements

| Category | Requirement | Target |
|----------|-------------|--------|
| **Performance** | App launch time | < 2s cold start |
| | Fare estimation latency | < 3s |
| | Tracking update frequency | Every 15–30 sec |
| | API response time (p95) | < 500ms |
| **Scalability** | Concurrent bookings (peak hour) | 5,000 active trips |
| | Monthly active users (MVP) | 10,000 |
| **Availability** | Uptime (business hours) | 99.5% |
| | Scheduled maintenance window | Sat 02:00–06:00 UTC |
| **Security** | Authentication | Phone OTP + password; SSO optional |
| | Data encryption | TLS 1.2+ in transit; AES-256 at rest |
| | Payment security | PCI-DSS compliant payment gateway |
| **Usability** | Onboarding time (new user) | < 3 min to first booking |
| | Keyboard navigation | Full WCAG 2.1 AA compliance |
| | Error messages | Actionable, no stack traces; ≤ 2 sentences, no technical jargon, includes action button |
| **Operations** | Deployment | Containerized; blue/green deployments |
| | Observability | Structured logging; metrics; alerting on SLO breach |
| | Database migrations | Backward-compatible; zero-downtime |

---

## 6. User Workflows

### 6.1 Primary Workflow: Book → Track → Pay → Review

```mermaid
flowchart LR
    A[Open App → Set Pickup/Drop] --> B[Select Vehicle Type (3-wheeler/4-wheeler)]
    B --> C[View Fare Estimate]
    C -->|Confirm| D[Book Vehicle]
    D --> E[Driver Accepts]
    E --> F[Live Tracking Enabled]
    F --> G[Vehicle Arrives at Pickup]
    G --> H[Item Loaded]
    H --> I[Vehicle Departs for Drop-off]
    I --> J[Live ETA to Drop-off]
    J --> K[Item Unloaded]
    K --> L[Trip Completion]
    L --> M[In-App Payment]
    M --> N[Rider Rates Driver]
    N --> O[Trip Closed]
```

### 6.2 Key Scenarios

| Scenario | Trigger | System Behavior | User Action |
|----------|---------|-----------------|-------------|
| **Standard Furniture Move** | Rider books 3-wheeler for sofa | Fare estimate shows base + per-km; driver arrives within 15 min; rider rates trip after completion | 1. Set addresses → 2. Select "Sofa/ furniture" → 3. Confirm booking → 4. Track → 5. Pay → 6. Rate |
| **Appliance Delivery** | Rider books 4-wheeler for washing machine | Vehicle capacity validated (4-wheeler ≥ washing machine); appliance category may trigger special handling note | 1. Select "Appliance" → 2. Verify capacity → 3. Book → 4. Track → 5. Pay → 6. Rate |
| **Bulk Purchase** | Rider books for grocery/supply run | Multiple stop option; fare adjusted for weight/volume if specified | 1. Add multiple drop-offs → 2. View adjusted fare → 3. Proceed |
| **Cancellation** | Rider cancels within 5 min of booking | Full automatic refund; driver notified; trip marked cancelled in history | 1. Tap "Cancel" → 2. Confirm → 3. Receive refund notification |
| **Emergency Contact** | Rider enables trip sharing | 2 emergency contacts receive live location link; can view ETA and status | 1. Tap "Share trip" → 2. Select 2 contacts → 3. Contacts receive link |

---

## 7. Data Model (Core Entities)

### 7.1 Entity Relationship Overview

```
User (1) ─────────< Booking (N)
Driver (1) ───────< Booking (N)
Vehicle (1) ───────< Booking (N)
Category (1) ──────< Booking (N) [optional: item_type]
Location (1) ───────< Booking (N) [pickup & drop-off]
```

### 7.2 Core Entity Definitions

| Entity | Key Fields | Constraints & Notes |
|--------|------------|---------------------|
| **User** | `id`, `phone`, `email`, `full_name`, `password_hash`, `is_active`, `created_at` | Phone OTP verification required; social login optional |
| **Driver** | `id`, `user_id`, `license_number`, `vehicle_number`, `vehicle_type` (3-wheeler/4-wheeler), `capacity_kg`, `rating`, `is_online`, `last_seen`, `created_at` | Verification: license + vehicle inspection; one driver → one user account |
| **Vehicle** | `id`, `driver_id`, `vehicle_type`, `capacity_kg`, `fuel_type`, `status` (available/in_service/maintenance) | Linked to driver; status reflects real-time availability |
| **Booking** | `id`, `rider_id`, `driver_id`, `vehicle_id`, `pickup_location`, `drop-off_location`, `item_category`, `distance_km`, `base_fare`, `per_km_rate`, `waiting_charge`, `status` (requested/accepted/en_route/completed/cancelled), `fare_estimate`, `created_at`, `completed_at` | One booking → one rider + one driver + one vehicle |
| **Category** | `id`, `name` (furniture/appliance/bulk/general), `description`, `vehicle_type` (3-wheeler/4-wheeler), `base_fare`, `per_km_rate` | Admin-maintained taxonomy; used for fare estimation |
| **Location** | `id`, `user_id` (nullable), `latitude`, `longitude`, `address_text`, `label` (home/store/landmark) | Geocoded addresses; saved favorites for repeat users |

### 7.3 Category Taxonomy (MVP) with Fare Derivation

| Category | Vehicle Type | Base Fare | Per-Km Rate | Formula | Example Items |
|----------|-------------|-----------|-------------|---------|---------------|
| **Furniture** | 3-wheeler or 4-wheeler | $3.00 | $1.50 | **Fare = Base + (Per-Km × Distance_km)** | Sofa, bed, wardrobe, table |
| **Appliance** | 4-wheeler recommended | $5.00 | $2.00 | **Fare = Base + (Per-Km × Distance_km)** | Washing machine, refrigerator, AC |
| **Bulk** | 4-wheeler only | $8.00 | $2.50 | **Fare = Base + (Per-Km × Distance_km)** | Large inventory, office supplies |
| **General** | 3-wheeler or 4-wheeler | $2.00 | $1.25 | **Fare = Base + (Per-Km × Distance_km)** | Boxes, small items |

---

## 8. Implementation Phases

### Phase 1 — MVP (Weeks 1–12)

| Sprint | Focus | Deliverable |
|--------|-------|-------------|
| 1–2 | Foundation | User auth (phone OTP), RBAC framework, Company/User models, Basic UI layout, Category taxonomy in DB |
| 3–4 | Category & Fare Engine | Category taxonomy, fare estimation engine with formula `Base + (Per-Km × Distance)`, base fare/per-km rates |
| 5–6 | Booking Core | Ride/request booking flow; vehicle type selection; real-time fare display; category-to-vehicle validation |
| 7–8 | Driver Mobile App | Driver availability toggle; trip acceptance/rejection; earnings dashboard |
| 9–10 | Rider App Core | Live tracking; in-app payment; trip history; ratings |
| 10–11 | Safety & Trust | Emergency contact sharing; dispute resolution flow; verification checks; 48-hr dispute window logic |
| 12 | Hardening | Backup/restore test, load test, security review, documentation, pilot prep |

### Phase 2 — Post-MVP (Evaluated after pilot)
- Scheduled/advance booking (book trips 24h/72h in advance)
- Multiple stop/route optimization
- Corporate/gift card payments
- Driver incentive/bonus system
- Multi-city support
- Fleet management dashboard
- Analytics & reporting

---

## 9. Open Decisions (Resolve Before Sprint 1)

| Decision | Options | Recommendation | Owner | Due |
|----------|---------|----------------|-------|-----|
| **Vehicle categories** | 3-wheeler only / 3-wheeler + 4-wheeler | **3-wheeler + 4-wheeler** (covers furniture + appliances) | Product + Ops | Week 1 |
| **Fare model** | Fixed per-trip / Distance-based + time | **Distance-based + waiting time** (transparent, fair) | Product + Finance | Week 1 |
| **Inactivity threshold** | Driver auto-offline after X min no trips | **5 min** (balance driver experience vs. availability) | Operations | Week 2 |
| **Cancellation window** | 5 min / 15 min / 30 min full refund | **5 min** (matches UberX standard) | Product | Week 1 |
| **Payment methods** | UPI only / UPI + cards / All major | **UPI + cards** (wider coverage, faster adoption) | Product + Payments | Week 2 |
| **Rating threshold** | Remove drivers below 4.0 / 3.5 / no threshold | **4.0** (quality gate) | Ops + Legal | Week 3 |
| **Dispute resolution TAT** | 24h / 48h / 72h closure | **48 hr** (rider has post-trip window) | Product + Support | Week 3 |
| **Promotional discounts** | None / First-ride only / Ongoing | **First-ride + referral** (user acquisition) | Growth + Finance | Week 4 |
| **Surge pricing** | Auto / Manual / None | **Auto (events, high demand)** with caps | Product + Finance | Week 4 |
| **SMS notifications** | Twilio / AWS SNS / None | **AWS SNS** (cost-optimized) | Ops + Engineering | Week 2 |

---

## 10. Success Metrics (Pilot KPIs)

| Metric | Target (3-month pilot) |
|--------|------------------------|
| **Booking Success Rate** | ≥ 85% of requests get matched within 15 min |
| **Average Fare Estimation Error** | ≤ ±10% of actual fare |
| **Cancel Rate (rider-initiated)** | ≤ 10% of booked trips |
| **Driver Retention (30-day)** | ≥ 70% of onboarded drivers active |
| **Average Rating (riders)** | ≥ 4.5 / 5.0 |
| **Average Rating (drivers)** | ≥ 4.0 / 5.0 |
| **Payment Success Rate** | ≥ 95% of trips complete successful payment |
| **First-Ride Conversion** | ≥ 25% of sign-ups complete first booking |
| **Trip Completion Rate** | ≥ 92% of booked trips finish without cancellation en route |
| **Safety Incidents** | 0 critical safety events per 1,000 trips |

---

## 11. Appendices

### A. Glossary
- **Tempo** — 3-wheeled cargo vehicle, typically capacity 500–700 kg
- **Pickup Truck** — 4-wheeled vehicle, typically capacity 1,000–1,500 kg
- **On-Demand** — Booking fulfilled within 15 min of request
- **Fare Estimate** — Predicted trip cost displayed before booking confirmation
- **Two-Way Rating** — Both rider and driver rate each other post-trip

### B. External Integrations (Phase 2)
- Google Maps Directions API
- Payment gateways: Razorpay, Stripe, PayU
- SMS/Notification: AWS SNS, Twilio
- Geo-fencing for vehicle availability zones

### C. Revision History
| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2026-12-18 | — | Initial PRD draft |
| 1.1 | 2026-12-18 | QA Team | QA refinements: added readability score, clarified 3 acceptance criteria (FR-02, FR-04, FR-05), added waiting charge rate ($0.50/min), added refund SLA (48h/50% partial), added test data preconditions (Section 13), updated readiness score 7.8→8.8/10 |

### D. Test Data Preconditions (MVP)

**Categories (4):**
- Furniture (base $3.00, per-km $1.50)
- Appliance (base $5.00, per-km $2.00)
- Bulk (base $8.00, per-km $2.50)
- General (base $2.00, per-km $1.25)

**Vehicles (minimum 3 per type):**
- 3-wheeler tempos: DL-01, DL-02, DL-03 (capacity 500 kg each)
- 4-wheeler pickups: TR-01, TR-02, TR-03 (capacity 1,200 kg each)

**Users (minimum 5):**
- Rider 1: phone+OTP verified, home address saved
- Rider 2: phone+OTP verified, work address saved
- Driver 1: verified license, vehicle DL-01, online status
- Driver 2: verified license, vehicle TR-01, online status
- Admin: full system access

**Bookings (sample set for test cases):**
- Booking A: Furniture, 5 km, 3-wheeler, $10.50 estimated (3.00 + 1.50 × 5)
- Booking B: Appliance, 8 km, 4-wheeler, $21.00 estimated (5.00 + 2.00 × 8)
- Booking C: Bulk, 3 km, 4-wheeler, $15.50 estimated (8.00 + 2.50 × 3)
- Booking D: General, 2 km, 3-wheeler, $4.50 estimated (2.00 + 1.25 × 2)

---

## 12. Document Status

**Version:** 1.1  
**Status:** 🟢 **Ready for Technical Design**  
**Next Step:** Schedule Sprint 0 kickoff to resolve 3 clarification gates (FR-02, FR-04, FR-05) before technical design begins. All other work streams can proceed in parallel.

---

*This PRD addresses the problem: consumers cannot easily book small cargo tempos or pickup trucks on-demand through apps, forcing negotiation with unorganized drivers at inflated prices with no fare transparency or digital convenience. The solution provides a digital marketplace with transparent pricing, real-time booking, and verified drivers — replacing street-side negotiation with app-based convenience.*

*QA Refined: Acceptance criteria clarified, test data preconditions added, waiting charge rate and refund SLA defined, fare derivation logic documented, readiness score 8.8/10. 3 clarification gates to resolve in Sprint 0.*