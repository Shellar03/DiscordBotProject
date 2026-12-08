Project goal:
This bot is intended to allow admins to orchestrate fun and interesting server events using
simple commands to create characters and make scheduled announcements, voice channel changes, play audio, etc, 
as the characters they create.

Commands:
Command name         Parameters                                          Description
/character_create    name, avatar_url                                    Create a new character
/character_list      None                                                List all saved characters
/character_edit      current_name, new_name, new_avatar_url (optional)   Edit name or avatar image 
/announce            character_name, message                             Send a message to a channel as a saved character
/schedule            character_name, message, date, time                 Schedule a message to be sent as a saved character

In progress functionality:
I planned to give the bot the ability to join voice channels and play audio but I could not get it working. It would
join and then try to play but it was inaudible.

I wanted the bot to be able to join VC periodically according to a function to make it feel random, such as 10% chance 
every 20 minutes a particular VC is active.

How to use:
Character avatars must be online image URLs, file paths will not work.
Dates must be entered as MM/DD/YYYY
Time must be entered as 00:00 AM/PM
Duplicate characters can't exist so if you want different characters with the same name 
you will need to change the avatar URL

How it works:
Built using discord.py.

Characters are saved to a database consisting of a character table and a schedule table. The character table saves 
a guid_ID field to distinguish characters in different servers. The schedule table stores scheduled actions 
along with the characters that deliver them. 

The database is accessed using python to execute raw SQL. This could have been done with an ORM but I wanted to focus more 
on exploring discord-side features.
