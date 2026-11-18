-- Sample data for the Event Management Database System.
-- At least 15 complete rows in every table. No column is NULL.
-- Run db/create_schema.sql first.

USE event_management;

INSERT INTO Organizers (OrganizerID, OrganizerName, Email, PhoneNumber) VALUES
  (1, 'SJSU Student Union Board', 'union.events@example.com', '(408) 555-0101'),
  (2, 'Hammer Theatre Center', 'boxoffice@example.com', '(408) 555-0102'),
  (3, 'San Jose Downtown Association', 'programs@example.com', '(408) 555-0103'),
  (4, 'The Tech Interactive', 'visits@example.com', '(408) 555-0104'),
  (5, 'SJSU Music Department', 'music.events@example.com', '(408) 555-0105'),
  (6, 'Guadalupe River Park Conservancy', 'riverpark@example.com', '(408) 555-0106'),
  (7, 'San Jose Museum of Art', 'learn@example.com', '(408) 555-0107'),
  (8, 'SAP Center Events', 'groups@example.com', '(408) 555-0108'),
  (9, 'SJSU Career Center', 'careers@example.com', '(408) 555-0109'),
  (10, 'History San Jose', 'history@example.com', '(408) 555-0110'),
  (11, 'SJSU Art and Design', 'art.events@example.com', '(408) 555-0111'),
  (12, 'Santa Clara County Library', 'library.events@example.com', '(408) 555-0112'),
  (13, 'San Jose Jazz', 'jazz@example.com', '(408) 555-0113'),
  (14, 'Spartan Athletics', 'tickets@example.com', '(408) 555-0114'),
  (15, 'Children''s Discovery Museum', 'museum.groups@example.com', '(408) 555-0115'),
  (16, 'SoFA District Collective', 'sofa.host@example.com', '(408) 555-0116');

INSERT INTO Events (EventID, OrganizerID, EventName, EventDate, Location, Capacity) VALUES
  (1, 5, 'Winter Choral Concert', '2026-12-08', 'SJSU Concert Hall', 220),
  (2, 3, 'Paseo Night Market', '2026-12-11', 'Paseo de San Antonio', 400),
  (3, 4, 'Tech Makers Weekend', '2026-12-13', 'The Tech Interactive', 150),
  (4, 6, 'River Park Lantern Walk', '2026-12-14', 'Guadalupe River Park', 180),
  (5, 16, 'SoFA Holiday Market', '2026-12-16', 'SoFA Street', 160),
  (6, 7, 'SJMA Late Shift', '2026-12-18', 'San Jose Museum of Art', 120),
  (7, 2, 'Hammer Theatre Open House', '2026-12-20', 'Hammer Theatre Center', 250),
  (8, 4, 'New Year Makers Lab', '2027-01-08', 'The Tech Interactive', 100),
  (9, 8, 'Spartan Basketball Watch Party', '2027-01-15', 'SAP Center', 800),
  (10, 9, 'Spring Career Fair Preview', '2027-01-22', 'Student Union Ballroom', 500),
  (11, 13, 'Jazz at SoFA', '2027-01-24', 'SoFA Market Stage', 90),
  (12, 14, 'Athletics Season Kickoff', '2027-01-30', 'CEFCU Stadium', 1000),
  (13, 15, 'Family Science Saturday', '2027-02-07', 'Children''s Discovery Museum', 200),
  (14, 10, 'Kelley Park History Walk', '2027-02-14', 'History Park San Jose', 40),
  (15, 11, 'Design Portfolio Night', '2027-02-21', 'Art Building Gallery', 80),
  (16, 12, 'King Library Author Talk', '2027-03-04', 'King Library Room 225', 60),
  (17, 1, 'Spring Club Showcase', '2027-03-12', 'Student Union Ballroom', 300),
  (18, 5, 'Chamber Choir Tour Preview', '2026-11-20', 'Music Building Recital Hall', 140);

INSERT INTO Attendees (AttendeeID, FirstName, LastName, Email) VALUES
  (1, 'Maya', 'Chen', 'maya.chen@example.com'),
  (2, 'Luis', 'Ortega', 'luis.ortega@example.com'),
  (3, 'Priya', 'Shah', 'priya.shah@example.com'),
  (4, 'Noah', 'Kim', 'noah.kim@example.com'),
  (5, 'Aisha', 'Rahman', 'aisha.rahman@example.com'),
  (6, 'Ethan', 'Brooks', 'ethan.brooks@example.com'),
  (7, 'Sofia', 'Alvarez', 'sofia.alvarez@example.com'),
  (8, 'Daniel', 'Okonkwo', 'daniel.okonkwo@example.com'),
  (9, 'Hannah', 'Berg', 'hannah.berg@example.com'),
  (10, 'Omar', 'Farouk', 'omar.farouk@example.com'),
  (11, 'Grace', 'Liu', 'grace.liu@example.com'),
  (12, 'Caleb', 'Nguyen', 'caleb.nguyen@example.com'),
  (13, 'Isla', 'Patel', 'isla.patel@example.com'),
  (14, 'Mateo', 'Ruiz', 'mateo.ruiz@example.com'),
  (15, 'Chloe', 'Anderson', 'chloe.anderson@example.com'),
  (16, 'Yuki', 'Tanaka', 'yuki.tanaka@example.com'),
  (17, 'Benjamin', 'Carter', 'benjamin.carter@example.com'),
  (18, 'Fatima', 'Hassan', 'fatima.hassan@example.com'),
  (19, 'Owen', 'Blake', 'owen.blake@example.com'),
  (20, 'Nina', 'Volkov', 'nina.volkov@example.com');

INSERT INTO Registrations (RegistrationID, EventID, AttendeeID, RegistrationDate, Status) VALUES
  (1, 1, 1, '2026-11-02', 'Confirmed'),
  (2, 1, 2, '2026-11-03', 'Confirmed'),
  (3, 1, 3, '2026-11-04', 'Confirmed'),
  (4, 1, 4, '2026-11-05', 'Confirmed'),
  (5, 2, 1, '2026-11-06', 'Confirmed'),
  (6, 2, 4, '2026-11-07', 'Confirmed'),
  (7, 2, 5, '2026-11-08', 'Confirmed'),
  (8, 3, 6, '2026-11-09', 'Confirmed'),
  (9, 3, 7, '2026-11-10', 'Waitlisted'),
  (10, 4, 8, '2026-11-11', 'Confirmed'),
  (11, 5, 9, '2026-11-12', 'Confirmed'),
  (12, 5, 10, '2026-11-13', 'Confirmed'),
  (13, 6, 1, '2026-11-14', 'Confirmed'),
  (14, 6, 10, '2026-11-15', 'Confirmed'),
  (15, 7, 11, '2026-11-16', 'Confirmed'),
  (16, 7, 12, '2026-11-17', 'Cancelled'),
  (17, 8, 12, '2026-11-18', 'Confirmed'),
  (18, 9, 13, '2026-11-19', 'Confirmed'),
  (19, 10, 14, '2026-11-20', 'Confirmed'),
  (20, 11, 15, '2026-11-21', 'Confirmed'),
  (21, 12, 16, '2026-11-22', 'Confirmed'),
  (22, 14, 17, '2026-11-23', 'Confirmed'),
  (23, 14, 18, '2026-11-24', 'Waitlisted'),
  (24, 15, 2, '2026-11-25', 'Confirmed'),
  (25, 17, 19, '2026-11-26', 'Confirmed'),
  (26, 18, 20, '2026-10-20', 'Confirmed'),
  (27, 18, 3, '2026-10-21', 'Confirmed'),
  (28, 4, 19, '2026-11-12', 'Confirmed');

ALTER TABLE Organizers AUTO_INCREMENT = 17;
ALTER TABLE Events AUTO_INCREMENT = 19;
ALTER TABLE Attendees AUTO_INCREMENT = 21;
ALTER TABLE Registrations AUTO_INCREMENT = 29;
