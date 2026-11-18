-- Event Management Database System
-- Recreates the database, tables, keys, and constraints.
-- Running this file deletes any existing event_management data.

DROP DATABASE IF EXISTS event_management;
CREATE DATABASE event_management
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
USE event_management;

-- BCNF relations:
-- Organizers(OrganizerID, OrganizerName, Email, PhoneNumber)
-- Events(EventID, OrganizerID, EventName, EventDate, Location, Capacity)
-- Attendees(AttendeeID, FirstName, LastName, Email)
-- Registrations(RegistrationID, EventID, AttendeeID, RegistrationDate, Status)

-- People and offices that host events.
CREATE TABLE Organizers (
  OrganizerID INT NOT NULL AUTO_INCREMENT,
  OrganizerName VARCHAR(100) NOT NULL,
  Email VARCHAR(120) NOT NULL,
  PhoneNumber VARCHAR(20) NOT NULL,
  PRIMARY KEY (OrganizerID),
  UNIQUE KEY uq_organizers_email (Email)
) ENGINE=InnoDB;

-- One organizer can host many events.
CREATE TABLE Events (
  EventID INT NOT NULL AUTO_INCREMENT,
  OrganizerID INT NOT NULL,
  EventName VARCHAR(150) NOT NULL,
  EventDate DATE NOT NULL,
  Location VARCHAR(150) NOT NULL,
  Capacity INT NOT NULL,
  PRIMARY KEY (EventID),
  CONSTRAINT chk_events_capacity CHECK (Capacity > 0),
  CONSTRAINT fk_events_organizer
    FOREIGN KEY (OrganizerID) REFERENCES Organizers (OrganizerID)
) ENGINE=InnoDB;

-- People who can register for events.
CREATE TABLE Attendees (
  AttendeeID INT NOT NULL AUTO_INCREMENT,
  FirstName VARCHAR(60) NOT NULL,
  LastName VARCHAR(60) NOT NULL,
  Email VARCHAR(120) NOT NULL,
  PRIMARY KEY (AttendeeID),
  UNIQUE KEY uq_attendees_email (Email)
) ENGINE=InnoDB;

-- Links one attendee to one event. The pair is unique so the same
-- person cannot be registered twice for the same event.
CREATE TABLE Registrations (
  RegistrationID INT NOT NULL AUTO_INCREMENT,
  EventID INT NOT NULL,
  AttendeeID INT NOT NULL,
  RegistrationDate DATE NOT NULL,
  Status VARCHAR(20) NOT NULL,
  PRIMARY KEY (RegistrationID),
  UNIQUE KEY uq_registrations_event_attendee (EventID, AttendeeID),
  CONSTRAINT chk_registrations_status
    CHECK (Status IN ('Confirmed', 'Waitlisted', 'Cancelled')),
  CONSTRAINT fk_registrations_event
    FOREIGN KEY (EventID) REFERENCES Events (EventID),
  CONSTRAINT fk_registrations_attendee
    FOREIGN KEY (AttendeeID) REFERENCES Attendees (AttendeeID)
) ENGINE=InnoDB;
