# ipmap
Do you like having all your docker services on one IP Address just with different ports?.. No?.. yeah me neither.
*clears throat* That's where ipmap comes in. ipmap forwards ports to new IP adress in one simple web ui!
And yes, this is a 100% certified free range vibe coded program. But this was at night and i needed to go have dinner sooooo.

## Usage
Ya go to whatever Linux machine you happen to have handy slap that tarball on there.
Once you've extracted it, you run `./install.sh` and sit back and relax for a bit.
To get the username and password for the webui run `sudo cat /etc/ipmap.env`.
To change the creds just edit `/etc/ipmap.env` and then `sudo systemctl restart ipmap`.
NOTE: This is debian only as thats what I use. Other Linuxes will come later.

## Gallery
![Screenshot](images/screenshot.png)
