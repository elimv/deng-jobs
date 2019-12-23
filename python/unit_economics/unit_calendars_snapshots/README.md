# Unit calendars

Builds the unit_calendars table the DWH

Description
- Table is a daily time-series for every unit
- Fields indicate what status each date on a unit's calendar occupied:
	- Booked ST: booked by a guest
	- Partner: booked by a partner
	- Employee: booked by an employee
	- lt_booked: booked by a tenant OR corporate guest
	- available_days: open date on calendar, unbooked
- A field calculates the # of days the unit has spent available for short term rentals (used to compute maturity)
