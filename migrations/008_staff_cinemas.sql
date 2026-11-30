CREATE TABLE IF NOT EXISTS cinema_booking.staff_cinemas (
    account_id uuid NOT NULL REFERENCES cinema_booking.accounts(id) ON DELETE CASCADE,
    cinema_id text NOT NULL,
    PRIMARY KEY (account_id, cinema_id)
);

ALTER TABLE cinema_booking.bookings ADD COLUMN IF NOT EXISTS cinema_id text;

-- Reconstruct the venue only when the original booking agrees with the catalog.
UPDATE cinema_booking.bookings b
SET cinema_id = COALESCE(c.id, 'dut-nguyen-du')
FROM cinema_catalog.screenings s
LEFT JOIN cinema_catalog.auditorium_cinemas ac ON ac.auditorium_id = s.auditorium_id
LEFT JOIN cinema_catalog.cinemas c ON c.id = ac.cinema_id
WHERE b.cinema_id IS NULL AND b.screening_id = s.id
  AND b.cinema_name = COALESCE(c.name, 'DUT Nguyễn Du');
