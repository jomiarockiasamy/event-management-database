-- Sample queries used by the Event Management application.
USE event_management;

-- Read upcoming events with the organizer and confirmed count.
SELECT e.EventID, e.EventName, e.EventDate, e.Location, e.Capacity,
       o.OrganizerName,
       (SELECT COUNT(*)
        FROM Registrations r
        WHERE r.EventID = e.EventID AND r.Status = 'Confirmed') AS ConfirmedCount
FROM Events e
JOIN Organizers o ON o.OrganizerID = e.OrganizerID
WHERE e.EventDate >= CURDATE()
ORDER BY e.EventDate ASC;

-- Search events by name or location.
SELECT EventID, EventName, EventDate, Location
FROM Events
WHERE EventName LIKE '%Jazz%' OR Location LIKE '%SoFA%'
ORDER BY EventDate;

-- Add an organizer.
INSERT INTO Organizers (OrganizerName, Email, PhoneNumber)
VALUES ('Campus Recreation', 'recreation@example.com', '(408) 555-0199');

-- Add an event for that organizer.
INSERT INTO Events (OrganizerID, EventName, EventDate, Location, Capacity)
VALUES (LAST_INSERT_ID(), 'Sunset Yoga on the Turf', '2027-04-02', 'Campus Turf', 40);

-- Update an event location.
UPDATE Events
SET Location = 'SJSU Concert Hall Lobby', Capacity = 240
WHERE EventID = 1;

-- Register an attendee when a seat is still open.
INSERT INTO Registrations (EventID, AttendeeID, RegistrationDate, Status)
VALUES (16, 5, '2026-12-06', 'Confirmed');

-- Move a registration to the waitlist.
UPDATE Registrations
SET Status = 'Waitlisted'
WHERE RegistrationID = 16;

-- Remove a cancelled registration.
DELETE FROM Registrations
WHERE RegistrationID = 16 AND Status = 'Cancelled';

-- Who is confirmed for one event.
SELECT a.FirstName, a.LastName, a.Email, r.RegistrationDate, r.Status
FROM Registrations r
JOIN Attendees a ON a.AttendeeID = r.AttendeeID
WHERE r.EventID = 1 AND r.Status = 'Confirmed'
ORDER BY a.LastName, a.FirstName;
