## MODIFIED Requirements

### Requirement: Bounded candidate metadata recovery

The system SHALL prioritize missing public abstracts with AI/material title clues using identity-verified public sources, bounded requests and durable retry backoff.

#### Scenario: Metadata recovered

- **WHEN** an exact DOI response or verified publisher abstract is available
- **THEN** the public abstract updates candidate evidence before relevance and topic classification without changing the item identity

#### Scenario: Failure or identity mismatch

- **WHEN** a request fails, returns challenge text or a different paper
- **THEN** the current public metadata is retained and the next attempt follows the persisted backoff
