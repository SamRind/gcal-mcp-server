#!/usr/bin/env python3
"""
Google Calendar MCP Server

Exposes Google Calendar functionality to AI assistants via MCP.
"""

import asyncio
import json
from datetime import datetime, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

from auth import get_service

# Initialize MCP server
server = Server("gcal-mcp-server")

# Default timezone (can be overridden per request)
DEFAULT_TZ = "America/Los_Angeles"


def get_calendar():
    """Get authenticated Calendar service."""
    return get_service()


def parse_datetime(dt_str: str, tz: str = DEFAULT_TZ) -> datetime:
    """Parse datetime string to timezone-aware datetime."""
    # Handle various formats
    formats = [
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%d",
    ]
    
    for fmt in formats:
        try:
            dt = datetime.strptime(dt_str, fmt)
            return dt.replace(tzinfo=ZoneInfo(tz))
        except ValueError:
            continue
    
    raise ValueError(f"Could not parse datetime: {dt_str}")


def format_event(event: dict) -> str:
    """Format a calendar event for display."""
    start = event.get('start', {})
    end = event.get('end', {})
    
    # Handle all-day vs timed events
    start_str = start.get('dateTime', start.get('date', 'Unknown'))
    end_str = end.get('dateTime', end.get('date', ''))
    
    # Parse and format nicely
    if 'T' in start_str:
        start_dt = datetime.fromisoformat(start_str.replace('Z', '+00:00'))
        start_formatted = start_dt.strftime("%b %d, %Y %I:%M %p")
    else:
        start_formatted = start_str
    
    summary = event.get('summary', '(No title)')
    location = event.get('location', '')
    event_id = event.get('id', '')
    
    result = f"• **{summary}**\n  📅 {start_formatted}"
    if location:
        result += f"\n  📍 {location}"
    result += f"\n  🔑 ID: {event_id}"
    
    return result


# ============ MCP Tools ============

@server.list_tools()
async def list_tools():
    """List available tools."""
    return [
        Tool(
            name="list_events",
            description="List upcoming calendar events. Returns events within the specified time range.",
            inputSchema={
                "type": "object",
                "properties": {
                    "days": {
                        "type": "integer",
                        "description": "Number of days to look ahead (default: 7)",
                        "default": 7
                    },
                    "max_results": {
                        "type": "integer", 
                        "description": "Maximum number of events to return (default: 20)",
                        "default": 20
                    },
                    "calendar_id": {
                        "type": "string",
                        "description": "Calendar ID (default: primary)",
                        "default": "primary"
                    }
                }
            }
        ),
        Tool(
            name="create_event",
            description="Create a new calendar event.",
            inputSchema={
                "type": "object",
                "properties": {
                    "summary": {
                        "type": "string",
                        "description": "Event title/summary"
                    },
                    "start_time": {
                        "type": "string",
                        "description": "Start time (e.g., '2024-03-15 14:00' or '2024-03-15T14:00:00')"
                    },
                    "end_time": {
                        "type": "string",
                        "description": "End time (e.g., '2024-03-15 15:00'). If not provided, defaults to 1 hour after start."
                    },
                    "description": {
                        "type": "string",
                        "description": "Event description/notes"
                    },
                    "location": {
                        "type": "string",
                        "description": "Event location"
                    },
                    "attendees": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of attendee email addresses"
                    },
                    "timezone": {
                        "type": "string",
                        "description": f"Timezone (default: {DEFAULT_TZ})",
                        "default": DEFAULT_TZ
                    },
                    "calendar_id": {
                        "type": "string",
                        "description": "Calendar ID (default: primary)",
                        "default": "primary"
                    }
                },
                "required": ["summary", "start_time"]
            }
        ),
        Tool(
            name="find_free_slots",
            description="Find available time slots in the calendar.",
            inputSchema={
                "type": "object",
                "properties": {
                    "days": {
                        "type": "integer",
                        "description": "Number of days to search (default: 7)",
                        "default": 7
                    },
                    "duration_minutes": {
                        "type": "integer",
                        "description": "Required slot duration in minutes (default: 60)",
                        "default": 60
                    },
                    "start_hour": {
                        "type": "integer",
                        "description": "Earliest hour to consider (default: 9)",
                        "default": 9
                    },
                    "end_hour": {
                        "type": "integer",
                        "description": "Latest hour to consider (default: 17)",
                        "default": 17
                    },
                    "calendar_id": {
                        "type": "string",
                        "description": "Calendar ID (default: primary)",
                        "default": "primary"
                    }
                }
            }
        ),
        Tool(
            name="update_event",
            description="Update an existing calendar event.",
            inputSchema={
                "type": "object",
                "properties": {
                    "event_id": {
                        "type": "string",
                        "description": "The event ID to update"
                    },
                    "summary": {
                        "type": "string",
                        "description": "New event title (optional)"
                    },
                    "start_time": {
                        "type": "string",
                        "description": "New start time (optional)"
                    },
                    "end_time": {
                        "type": "string",
                        "description": "New end time (optional)"
                    },
                    "description": {
                        "type": "string",
                        "description": "New description (optional)"
                    },
                    "location": {
                        "type": "string",
                        "description": "New location (optional)"
                    },
                    "calendar_id": {
                        "type": "string",
                        "description": "Calendar ID (default: primary)",
                        "default": "primary"
                    }
                },
                "required": ["event_id"]
            }
        ),
        Tool(
            name="delete_event",
            description="Delete/cancel a calendar event.",
            inputSchema={
                "type": "object",
                "properties": {
                    "event_id": {
                        "type": "string",
                        "description": "The event ID to delete"
                    },
                    "calendar_id": {
                        "type": "string",
                        "description": "Calendar ID (default: primary)",
                        "default": "primary"
                    }
                },
                "required": ["event_id"]
            }
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict):
    """Handle tool calls."""
    
    try:
        if name == "list_events":
            return await handle_list_events(arguments)
        elif name == "create_event":
            return await handle_create_event(arguments)
        elif name == "find_free_slots":
            return await handle_find_free_slots(arguments)
        elif name == "update_event":
            return await handle_update_event(arguments)
        elif name == "delete_event":
            return await handle_delete_event(arguments)
        else:
            return [TextContent(type="text", text=f"Unknown tool: {name}")]
    except Exception as e:
        return [TextContent(type="text", text=f"Error: {str(e)}")]


async def handle_list_events(args: dict):
    """List upcoming calendar events."""
    days = args.get('days', 7)
    max_results = args.get('max_results', 20)
    calendar_id = args.get('calendar_id', 'primary')
    
    service = get_calendar()
    
    now = datetime.utcnow()
    time_min = now.isoformat() + 'Z'
    time_max = (now + timedelta(days=days)).isoformat() + 'Z'
    
    events_result = service.events().list(
        calendarId=calendar_id,
        timeMin=time_min,
        timeMax=time_max,
        maxResults=max_results,
        singleEvents=True,
        orderBy='startTime'
    ).execute()
    
    events = events_result.get('items', [])
    
    if not events:
        return [TextContent(type="text", text=f"No events found in the next {days} days.")]
    
    formatted = [f"📅 **Upcoming Events** (next {days} days)\n"]
    for event in events:
        formatted.append(format_event(event))
    
    return [TextContent(type="text", text="\n\n".join(formatted))]


async def handle_create_event(args: dict):
    """Create a new calendar event."""
    summary = args['summary']
    start_time = args['start_time']
    end_time = args.get('end_time')
    description = args.get('description', '')
    location = args.get('location', '')
    attendees = args.get('attendees', [])
    timezone = args.get('timezone', DEFAULT_TZ)
    calendar_id = args.get('calendar_id', 'primary')
    
    # Parse times
    start_dt = parse_datetime(start_time, timezone)
    if end_time:
        end_dt = parse_datetime(end_time, timezone)
    else:
        end_dt = start_dt + timedelta(hours=1)
    
    # Build event body
    event_body = {
        'summary': summary,
        'start': {
            'dateTime': start_dt.isoformat(),
            'timeZone': timezone,
        },
        'end': {
            'dateTime': end_dt.isoformat(),
            'timeZone': timezone,
        },
    }
    
    if description:
        event_body['description'] = description
    if location:
        event_body['location'] = location
    if attendees:
        event_body['attendees'] = [{'email': email} for email in attendees]
    
    service = get_calendar()
    event = service.events().insert(calendarId=calendar_id, body=event_body).execute()
    
    return [TextContent(
        type="text",
        text=f"✅ Event created!\n\n{format_event(event)}\n\n🔗 {event.get('htmlLink', '')}"
    )]


async def handle_find_free_slots(args: dict):
    """Find free time slots in the calendar."""
    days = args.get('days', 7)
    duration_minutes = args.get('duration_minutes', 60)
    start_hour = args.get('start_hour', 9)
    end_hour = args.get('end_hour', 17)
    calendar_id = args.get('calendar_id', 'primary')
    
    service = get_calendar()
    tz = ZoneInfo(DEFAULT_TZ)
    
    now = datetime.now(tz)
    time_min = now.isoformat()
    time_max = (now + timedelta(days=days)).isoformat()
    
    # Get existing events
    events_result = service.events().list(
        calendarId=calendar_id,
        timeMin=time_min,
        timeMax=time_max,
        singleEvents=True,
        orderBy='startTime'
    ).execute()
    
    events = events_result.get('items', [])
    
    # Parse busy times
    busy_times = []
    for event in events:
        start = event.get('start', {})
        end = event.get('end', {})
        
        start_str = start.get('dateTime', start.get('date'))
        end_str = end.get('dateTime', end.get('date'))
        
        if start_str and end_str:
            try:
                busy_start = datetime.fromisoformat(start_str.replace('Z', '+00:00'))
                busy_end = datetime.fromisoformat(end_str.replace('Z', '+00:00'))
                busy_times.append((busy_start, busy_end))
            except:
                pass
    
    # Find free slots
    free_slots = []
    current_date = now.date()
    
    for day_offset in range(days):
        check_date = current_date + timedelta(days=day_offset)
        
        # Skip weekends (optional - could make configurable)
        if check_date.weekday() >= 5:
            continue
        
        day_start = datetime(check_date.year, check_date.month, check_date.day, 
                            start_hour, 0, 0, tzinfo=tz)
        day_end = datetime(check_date.year, check_date.month, check_date.day,
                          end_hour, 0, 0, tzinfo=tz)
        
        # Skip if in the past
        if day_end < now:
            continue
        if day_start < now:
            day_start = now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        
        # Check each hour slot
        current_time = day_start
        while current_time + timedelta(minutes=duration_minutes) <= day_end:
            slot_end = current_time + timedelta(minutes=duration_minutes)
            
            # Check if slot conflicts with busy times
            is_free = True
            for busy_start, busy_end in busy_times:
                if not (slot_end <= busy_start or current_time >= busy_end):
                    is_free = False
                    break
            
            if is_free:
                free_slots.append(current_time)
                if len(free_slots) >= 10:  # Limit results
                    break
            
            current_time += timedelta(minutes=30)  # Check every 30 min
        
        if len(free_slots) >= 10:
            break
    
    if not free_slots:
        return [TextContent(type="text", text=f"No free {duration_minutes}-minute slots found in the next {days} days during business hours.")]
    
    formatted = [f"🟢 **Available {duration_minutes}-minute slots** (next {days} days)\n"]
    for slot in free_slots:
        formatted.append(f"• {slot.strftime('%A, %b %d at %I:%M %p')}")
    
    return [TextContent(type="text", text="\n".join(formatted))]


async def handle_update_event(args: dict):
    """Update an existing event."""
    event_id = args['event_id']
    calendar_id = args.get('calendar_id', 'primary')
    
    service = get_calendar()
    
    # Get existing event
    event = service.events().get(calendarId=calendar_id, eventId=event_id).execute()
    
    # Update fields if provided
    if 'summary' in args:
        event['summary'] = args['summary']
    if 'description' in args:
        event['description'] = args['description']
    if 'location' in args:
        event['location'] = args['location']
    
    timezone = args.get('timezone', DEFAULT_TZ)
    
    if 'start_time' in args:
        start_dt = parse_datetime(args['start_time'], timezone)
        event['start'] = {'dateTime': start_dt.isoformat(), 'timeZone': timezone}
    
    if 'end_time' in args:
        end_dt = parse_datetime(args['end_time'], timezone)
        event['end'] = {'dateTime': end_dt.isoformat(), 'timeZone': timezone}
    
    updated = service.events().update(
        calendarId=calendar_id, 
        eventId=event_id, 
        body=event
    ).execute()
    
    return [TextContent(
        type="text",
        text=f"✅ Event updated!\n\n{format_event(updated)}"
    )]


async def handle_delete_event(args: dict):
    """Delete a calendar event."""
    event_id = args['event_id']
    calendar_id = args.get('calendar_id', 'primary')
    
    service = get_calendar()
    
    # Get event details before deleting (for confirmation message)
    try:
        event = service.events().get(calendarId=calendar_id, eventId=event_id).execute()
        summary = event.get('summary', '(No title)')
    except:
        summary = '(Unknown)'
    
    service.events().delete(calendarId=calendar_id, eventId=event_id).execute()
    
    return [TextContent(
        type="text",
        text=f"🗑️ Event deleted: **{summary}** (ID: {event_id})"
    )]


async def main():
    """Run the MCP server."""
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options()
        )


if __name__ == "__main__":
    asyncio.run(main())
