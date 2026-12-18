# -*- coding: utf-8 -*-
# for localized messages
from .__init__ import _
import os
import re
from shlex import quote
from tempfile import mkstemp

from enigma import eTimer
from Components.Console import Console
from Components.Harddisk import harddiskmanager  # global harddiskmanager
from xml.etree.cElementTree import parse as cet_parse

XML_FSTAB = "/etc/enigma2/automounts.xml"


def mountedFilesystemDetails():
	result = {}
	with open('/proc/mounts') as mounts:
		for line in mounts:
			fields = line.split()
			if len(fields) >= 3:
				path = re.sub(r'\\([0-7]{3})', lambda match: chr(int(match.group(1), 8)), fields[1])
				source = re.sub(r'\\([0-7]{3})', lambda match: chr(int(match.group(1), 8)), fields[0])
				result[path] = (source, fields[2])
	return result


def mountedFilesystems():
	return {path: details[1] for path, details in mountedFilesystemDetails().items()}


def rm_rf(d):  # only for removing the ipkg stuff from /media/hdd subdirs
	try:
		for path in (os.path.join(d, f) for f in os.listdir(d)):
			if os.path.isdir(path):
				rm_rf(path)
			else:
				os.unlink(path)
		os.rmdir(d)
	except Exception as ex:
		print("AutoMount failed to remove", d, "Error:", ex)


class AutoMount():
	"""Manages Mounts declared in a XML-Document."""

	def __init__(self):
		self.automounts = {}
		self.restartConsole = Console()
		self.MountConsole = Console()
		self.removeConsole = Console()
		self.activeMountsCounter = 0
		self.checkList = []
		self.mountFailures = False
		self.restartTarget = None
		self.credentialsFiles = {}
		# Initialize Timer
		self.callback = None
		self.timer = eTimer()
		self.timer.callback.append(self.mountTimeout)

		self.getAutoMountPoints()

	def getAutoMountPoints(self, callback=None, restart=False, restartTarget=None):
		# Initialize mounts to empty list
		automounts = []
		self.automounts = {}
		self.activeMountsCounter = 0
		self.mountFailures = False
		self.restartTarget = restartTarget
		if not os.path.exists(XML_FSTAB):
			if callback is not None:
				callback(restartTarget is None)
			return
		file = open(XML_FSTAB, 'r')
		tree = cet_parse(file).getroot()
		file.close()

		def enc(val):
			return val

		def getValue(definitions, default):
			# Initialize Output
			ret = ""
			# How many definitions are present
			Len = len(definitions)
			return Len > 0 and definitions[Len - 1].text or default

		mountusing = 0  # 0=old_enigma2, 1 =fstab, 2=enigma2
		# Config is stored in "mountmanager" element
		# Read out NFS Mounts
		for autofs in tree.findall("autofs"):
			mountusing = 1
			for nfs in autofs.findall("nfs"):
				for mount in nfs.findall("mount"):
					data = {'isMounted': False, 'mountusing': False, 'active': False, 'ip': False, 'sharename': False, 'sharedir': False, 'username': False, 'password': False, 'mounttype': False, 'options': False, 'hdd_replacement': False}
					try:
						data['mountusing'] = enc('autofs')
						data['mounttype'] = enc('nfs')
						data['active'] = getValue(mount.findall("active"), False)
						if data["active"] == 'True' or data["active"] == True:
							self.activeMountsCounter += 1
						data['hdd_replacement'] = getValue(mount.findall("hdd_replacement"), "False")
						data['ip'] = getValue(mount.findall("ip"), "192.168.0.0")
						data['sharedir'] = getValue(mount.findall("sharedir"), "/media/hdd/")
						data['sharename'] = getValue(mount.findall("sharename"), "MEDIA")
						data['options'] = getValue(mount.findall("options"), "rw,nolock,tcp,utf8")
						self.automounts[data['sharename']] = data
					except Exception as e:
						print("[MountManager] Error reading Mounts:", e)
			for cifs in autofs.findall("cifs"):
				for mount in cifs.findall("mount"):
					data = {'isMounted': False, 'mountusing': False, 'active': False, 'ip': False, 'sharename': False, 'sharedir': False, 'username': False, 'password': False, 'mounttype': False, 'options': False, 'hdd_replacement': False}
					try:
						data['mountusing'] = enc('autofs')
						data['mounttype'] = enc('cifs')
						data['active'] = getValue(mount.findall("active"), False)
						if data["active"] == 'True' or data["active"] == True:
							self.activeMountsCounter += 1
						data['hdd_replacement'] = getValue(mount.findall("hdd_replacement"), "False")
						data['ip'] = getValue(mount.findall("ip"), "192.168.0.0")
						data['sharedir'] = getValue(mount.findall("sharedir"), "/media/hdd/")
						data['sharename'] = getValue(mount.findall("sharename"), "MEDIA")
						data['options'] = getValue(mount.findall("options"), "rw,utf8")
						data['username'] = getValue(mount.findall("username"), "guest")
						data['password'] = getValue(mount.findall("password"), "")
						self.automounts[data['sharename']] = data
					except Exception as e:
						print("[MountManager] Error reading Mounts:", e)

		for fstab in tree.findall("fstab"):
			mountusing = 2
			for nfs in fstab.findall("nfs"):
				for mount in nfs.findall("mount"):
					data = {'isMounted': False, 'mountusing': False, 'active': False, 'ip': False, 'sharename': False, 'sharedir': False, 'username': False, 'password': False, 'mounttype': False, 'options': False, 'hdd_replacement': False}
					try:
						data['mountusing'] = enc('fstab')
						data['mounttype'] = enc('nfs')
						data['active'] = getValue(mount.findall("active"), False)
						if data["active"] == 'True' or data["active"] == True:
							self.activeMountsCounter += 1
						data['hdd_replacement'] = getValue(mount.findall("hdd_replacement"), "False")
						data['ip'] = getValue(mount.findall("ip"), "192.168.0.0")
						data['sharedir'] = getValue(mount.findall("sharedir"), "/media/hdd/")
						data['sharename'] = getValue(mount.findall("sharename"), "MEDIA")
						data['options'] = getValue(mount.findall("options"), "rw,nolock,tcp,utf8")
						self.automounts[data['sharename']] = data
					except Exception as e:
						print("[MountManager] Error reading Mounts:", e)
			for cifs in fstab.findall("cifs"):
				for mount in cifs.findall("mount"):
					data = {'isMounted': False, 'mountusing': False, 'active': False, 'ip': False, 'sharename': False, 'sharedir': False, 'username': False, 'password': False, 'mounttype': False, 'options': False, 'hdd_replacement': False}
					try:
						data['mountusing'] = enc('fstab')
						data['mounttype'] = enc('cifs')
						data['active'] = getValue(mount.findall("active"), False)
						if data["active"] == 'True' or data["active"] == True:
							self.activeMountsCounter += 1
						data['hdd_replacement'] = getValue(mount.findall("hdd_replacement"), "False")
						data['ip'] = getValue(mount.findall("ip"), "192.168.0.0")
						data['sharedir'] = getValue(mount.findall("sharedir"), "/media/hdd/")
						data['sharename'] = getValue(mount.findall("sharename"), "MEDIA")
						data['options'] = getValue(mount.findall("options"), "rw,utf8")
						data['username'] = getValue(mount.findall("username"), "guest")
						data['password'] = getValue(mount.findall("password"), "")
						self.automounts[data['sharename']] = data
					except Exception as e:
						print("[MountManager] Error reading Mounts:", e)

		for enigma2 in tree.findall("enigma2"):
			mountusing = 3
			for nfs in enigma2.findall("nfs"):
				for mount in nfs.findall("mount"):
					data = {'isMounted': False, 'mountusing': False, 'active': False, 'ip': False, 'sharename': False, 'sharedir': False, 'username': False, 'password': False, 'mounttype': False, 'options': False, 'hdd_replacement': False}
					try:
						data['mountusing'] = enc('enigma2')
						data['mounttype'] = enc('nfs')
						data['active'] = getValue(mount.findall("active"), False)
						if data["active"] == 'True' or data["active"] == True:
							self.activeMountsCounter += 1
						data['hdd_replacement'] = getValue(mount.findall("hdd_replacement"), "False")
						data['ip'] = getValue(mount.findall("ip"), "192.168.0.0")
						data['sharedir'] = getValue(mount.findall("sharedir"), "/exports/")
						data['sharename'] = getValue(mount.findall("sharename"), "MEDIA")
						data['options'] = getValue(mount.findall("options"), "rw,nolock,tcp,utf8")
						self.automounts[data['sharename']] = data
					except Exception as e:
						print("[MountManager] Error reading Mounts:", e)
				# Read out CIFS Mounts
			for cifs in enigma2.findall("cifs"):
				for mount in cifs.findall("mount"):
					data = {'isMounted': False, 'mountusing': False, 'active': False, 'ip': False, 'sharename': False, 'sharedir': False, 'username': False, 'password': False, 'mounttype': False, 'options': False, 'hdd_replacement': False}
					try:
						data['mountusing'] = enc('enigma2')
						data['mounttype'] = enc('cifs')
						data['active'] = getValue(mount.findall("active"), False)
						if data["active"] == 'True' or data["active"] == True:
							self.activeMountsCounter += 1
						data['hdd_replacement'] = getValue(mount.findall("hdd_replacement"), "False")
						data['ip'] = getValue(mount.findall("ip"), "192.168.0.0")
						data['sharedir'] = getValue(mount.findall("sharedir"), "/exports/")
						data['sharename'] = getValue(mount.findall("sharename"), "MEDIA")
						data['options'] = getValue(mount.findall("options"), "rw,utf8")
						data['username'] = getValue(mount.findall("username"), "guest")
						data['password'] = getValue(mount.findall("password"), "")
						self.automounts[data['sharename']] = data
					except Exception as e:
						print("[MountManager] Error reading Mounts:", e)

		if mountusing == 0:
			for nfs in tree.findall("nfs"):
				for mount in nfs.findall("mount"):
					data = {'isMounted': False, 'mountusing': False, 'active': False, 'ip': False, 'sharename': False, 'sharedir': False, 'username': False, 'password': False, 'mounttype': False, 'options': False, 'hdd_replacement': False}
					try:
						data['mountusing'] = enc('old_enigma2')
						data['mounttype'] = enc('nfs')
						data['active'] = getValue(mount.findall("active"), False)
						if data["active"] == 'True' or data["active"] == True:
							self.activeMountsCounter += 1
						data['hdd_replacement'] = getValue(mount.findall("hdd_replacement"), "False")
						data['ip'] = getValue(mount.findall("ip"), "192.168.0.0")
						data['sharedir'] = getValue(mount.findall("sharedir"), "/exports/")
						data['sharename'] = getValue(mount.findall("sharename"), "MEDIA")
						data['options'] = getValue(mount.findall("options"), "rw,nolock,tcp,utf8")
						self.automounts[data['sharename']] = data
					except Exception as e:
						print("[MountManager] Error reading Mounts:", e)
			for cifs in tree.findall("cifs"):
				for mount in cifs.findall("mount"):
					data = {'isMounted': False, 'mountusing': False, 'active': False, 'ip': False, 'sharename': False, 'sharedir': False, 'username': False, 'password': False, 'mounttype': False, 'options': False, 'hdd_replacement': False}
					try:
						data['mountusing'] = enc('old_enigma2')
						data['mounttype'] = enc('cifs')
						data['active'] = getValue(mount.findall("active"), False)
						if data["active"] == 'True' or data["active"] == True:
							self.activeMountsCounter += 1
						data['hdd_replacement'] = getValue(mount.findall("hdd_replacement"), "False")
						data['ip'] = getValue(mount.findall("ip"), "192.168.0.0")
						data['sharedir'] = getValue(mount.findall("sharedir"), "/exports/")
						data['sharename'] = getValue(mount.findall("sharename"), "MEDIA")
						data['options'] = getValue(mount.findall("options"), "rw,utf8")
						data['username'] = getValue(mount.findall("username"), "guest")
						data['password'] = getValue(mount.findall("password"), "")
						self.automounts[data['sharename']] = data
					except Exception as e:
						print("[MountManager] Error reading Mounts:", e)

		try:
			mounted = mountedFilesystems()
		except OSError as err:
			print("[NetworkBrowser] Unable to read mounted filesystems: %s" % err)
			if callback is not None:
				callback(False)
			return
		for data in self.automounts.values():
			if data['mountusing'] == 'autofs':
				path = os.path.join('/media/autofs', data['sharename'])
			elif data['hdd_replacement'] in ('True', True):
				path = '/media/hdd'
			else:
				path = os.path.join('/media/net', data['sharename'])
			data['isMounted'] = mounted.get(path) in ('nfs', 'nfs4', 'cifs', 'smb3')
		if restartTarget is not None and restartTarget not in self.automounts:
			print("[NetworkBrowser] Configured mount was not found: %s" % restartTarget)
			if callback is not None:
				callback(False)
			return
		self.checkList = [restartTarget] if restartTarget is not None else list(self.automounts.keys())
		if not self.checkList:
			# print "[NetworkBrowser] self.automounts without mounts",self.automounts
			if callback is not None:
				callback(True)
		else:
			self.CheckMountPoint(self.checkList.pop(), callback, restart)

	def recoverMissingEnigmaMounts(self, callback):
		if self.checkList or (self.MountConsole and self.MountConsole.appContainers) or self.timer.isActive():
			print("[NetworkBrowser] Mount manager is busy")
			callback(False)
			return
		try:
			mounted = mountedFilesystems()
		except OSError as err:
			print("[NetworkBrowser] Unable to read mounted filesystems: %s" % err)
			callback(False)
			return
		self.mountFailures = False
		self.restartTarget = None
		self.checkList = []
		for name, data in self.automounts.items():
			if data['active'] not in ('True', True):
				continue
			if data['mountusing'] == 'autofs':
				path = os.path.join('/media/autofs', data['sharename'])
				data['isMounted'] = path in mounted
				if mounted.get('/media/autofs') == 'autofs':
					harddiskmanager.addMountedPartition(path, data['sharename'])
					if data['hdd_replacement'] in ('True', True):
						try:
							if not os.path.lexists('/media/hdd'):
								os.symlink(path, '/media/hdd')
							elif not os.path.islink('/media/hdd') or os.readlink('/media/hdd') != path:
								print("[NetworkBrowser] /media/hdd is already in use")
								self.mountFailures = True
						except OSError as err:
							print("[NetworkBrowser] Unable to prepare /media/hdd: %s" % err)
							self.mountFailures = True
				else:
					self.mountFailures = True
				continue
			path = '/media/hdd' if data['hdd_replacement'] in ('True', True) else os.path.join('/media/net', data['sharename'])
			filesystem = mounted.get(path)
			data['isMounted'] = filesystem in ('nfs', 'nfs4', 'cifs', 'smb3')
			if data['isMounted']:
				harddiskmanager.addMountedPartition(path, data['sharename'])
			elif filesystem:
				print("[NetworkBrowser] Mount point is occupied by another filesystem: %s" % path)
				self.mountFailures = True
			elif data['mountusing'] in ('enigma2', 'old_enigma2'):
				self.checkList.append(name)
		if self.checkList:
			self.CheckMountPoint(self.checkList.pop(), callback, False)
		else:
			callback(not self.mountFailures)

	def sanitizeOptions(self, origOptions, cifs=False, fstab=False, autofs=False):
		options = origOptions.strip()
		options = options.replace('utf8', 'iocharset=utf8')
		if fstab:
			if not options:
				options = 'rw'
				if not cifs:
					options += ',nfsvers=3,rsize=8192,wsize=8192,proto=tcp'
			else:
				if not cifs:
					options += ',nfsvers=3'
					if 'rsize' not in options:
						options += ',rsize=8192'
					if 'wsize' not in options:
						options += ',wsize=8192'
					if 'tcp' not in options and 'udp' not in options:
						options += ',proto=tcp'
					options = options + ',timeo=14,soft'
		elif autofs:
			if not options:
				options = 'rw'
				if not cifs:
					options += ',nfsvers=3,rsize=8192,wsize=8192'
			else:
				if not cifs:
					options += ',nfsvers=3'
					if 'rsize' not in options:
						options += ',rsize=8192'
					if 'wsize' not in options:
						options += ',wsize=8192'
					if 'tcp' not in options and 'udp' not in options:
						options += ',proto=tcp'
					options = options + ',timeo=14,soft'
		else:
			if not options:
				options = 'rw,rsize=8192,wsize=8192'
				if not cifs:
					options += ',proto=tcp'
			else:
				if not cifs:
					if 'rsize' not in options:
						options += ',rsize=8192'
					if 'wsize' not in options:
						options += ',wsize=8192'
					if 'tcp' not in options and 'udp' not in options:
						options += ',proto=tcp'
		return options

	def CheckMountPoint(self, item, callback, restart):
		data = self.automounts[item]
		restartThis = restart and (self.restartTarget is None or item == self.restartTarget)
		if not self.MountConsole:
			self.MountConsole = Console()

		command = []
		mountcommand = None
		if data['mountusing'] == 'autofs':
			path = os.path.join('/media/autofs', data['sharename'])
		elif data['hdd_replacement'] == 'True' or data['hdd_replacement'] is True:
			path = os.path.join('/media/hdd')
		else:
			path = os.path.join('/media/net', data['sharename'])
		try:
			mounted = mountedFilesystems().get(path)
		except OSError as err:
			self.MountStateError(err, callback)
			return
		if mounted and mounted not in ('nfs', 'nfs4', 'cifs', 'smb3', 'autofs'):
			print("[NetworkBrowser] Mount point is occupied by another filesystem: %s" % path)
			self.mountFailures = True
			self.CheckMountPointFinished([data, callback, restart])
			return
		if mounted and data['mountusing'] != 'autofs':
			if restartThis or data['active'] not in ('True', True):
				self.MountConsole.ePopen(('umount', 'umount', path), self.CheckUnmountFinished, (item, callback, restart))
			else:
				self.CheckMountPointFinished([data, callback, restart])
			return
		if self.activeMountsCounter != 0:
			if data['active'] == 'True' or data['active'] is True:
				if data['mountusing'] == 'autofs' and restartThis:
					mountcommand = "if pidof automount >/dev/null; then /etc/init.d/autofs reload; else /etc/init.d/autofs start; fi && pidof automount >/dev/null"
				elif data['mountusing'] == 'fstab':
					mountcommand = 'mount ' + quote(path)
				elif data['mountusing'] == 'enigma2' or data['mountusing'] == 'old_enigma2':
					if data['mounttype'] == 'nfs':
						if not mounted:
							tmpcmd = 'mount -t nfs -o ' + quote(self.sanitizeOptions(data['options'])) + ' ' + quote(data['ip'] + ':/' + data['sharedir']) + ' ' + quote(path)
							mountcommand = tmpcmd
					elif data['mounttype'] == 'cifs':
						if not mounted:
							options = self.sanitizeOptions(data['options'], cifs=True).split(',')
							alternate = None
							safeOptions = []
							for option in options:
								key, separator, value = option.partition('=')
								key = key.strip().lower()
								if key in ('pass2', 'password2') and separator:
									alternate = value
								elif key not in ('user', 'username', 'pass', 'password'):
									safeOptions.append(option)
							try:
								credentials = self.writeCredentials(data, alternate)
							except (OSError, ValueError) as err:
								print("[NetworkBrowser] Unable to prepare CIFS credentials: %s" % err)
								self.mountFailures = True
								self.CheckMountPointFinished([data, callback, restart])
								return
							self.credentialsFiles[id(data)] = credentials
							safeOptions += ['noatime', 'noserverino', 'credentials=' + credentials]
							tmpcmd = 'mount -t cifs -o ' + quote(','.join(safeOptions)) + ' ' + quote('//' + data['ip'] + '/' + data['sharedir']) + ' ' + quote(path)
							mountcommand = tmpcmd

		if mountcommand is not None:
			if data['mountusing'] != 'autofs' and not os.path.exists(path):
				command.append('mkdir -p ' + quote(path))
			command.append('sleep 2')
			command.append(mountcommand)
			print('command', command)
			self.RunMountCommands(command, [data, callback, restart])
		else:
			self.CheckMountPointFinished([data, callback, restart])

	def RunMountCommands(self, commands, extra_args):
		command = commands.pop(0)
		self.MountConsole.ePopen(command, self.MountCommandFinished, (commands, extra_args))

	def MountCommandFinished(self, output, retval, extra_args):
		commands, mount_args = extra_args
		if retval:
			print("[NetworkBrowser] Mount operation for %s failed with status %s" % (mount_args[0]['sharename'], retval))
			self.mountFailures = True
			self.CheckMountPointFinished(mount_args)
		elif commands:
			self.RunMountCommands(commands, mount_args)
		else:
			self.CheckMountPointFinished(mount_args)

	def writeCredentials(self, data, alternate=None):
		username = data['username']
		password = data['password']
		values = (username, password) if alternate is None else (username, password, alternate)
		if any('\n' in value or '\r' in value for value in values):
			raise ValueError("CIFS credentials cannot contain line breaks")
		fd, path = mkstemp(prefix='networkbrowser-', dir='/tmp')
		try:
			with os.fdopen(fd, 'w', encoding='utf-8') as credentials:
				credentials.write('username=%s\npassword=%s\n' % (username, password))
				if alternate is not None:
					credentials.write('password2=%s\n' % alternate)
		except OSError:
			os.unlink(path)
			raise
		return path

	def CheckUnmountFinished(self, output, retval, extra_args):
		item, callback, restart = extra_args
		data = self.automounts[item]
		path = '/media/hdd' if data['hdd_replacement'] in ('True', True) else os.path.join('/media/net', data['sharename'])
		try:
			mounted = path in mountedFilesystems()
		except OSError as err:
			self.MountStateError(err, callback)
			return
		if retval or mounted:
			print("[NetworkBrowser] Unable to unmount %s (status %s)" % (item, retval))
			self.mountFailures = True
			self.CheckMountPointFinished([data, callback, restart])
		else:
			self.CheckMountPoint(item, callback, restart)

	def CheckMountPointFinished(self, extra_args):
# 		print "[NetworkBrowser] CheckMountPointFinished"
		(data, callback, restart) = extra_args
		credentials = self.credentialsFiles.pop(id(data), None)
		if credentials:
			try:
				os.unlink(credentials)
			except OSError as err:
				print("[NetworkBrowser] Unable to remove temporary CIFS credentials: %s" % err)
				self.mountFailures = True
		hdd_dir = '/media/hdd'
		sharename = data['sharename']
		sharepath = os.path.join('/media/net', sharename)
		if data['mountusing'] == 'autofs':
			sharepath = os.path.join('/media/autofs', sharename)
			path = os.path.join('/media/autofs', sharename)
		elif data['hdd_replacement'] == 'True' or data['hdd_replacement'] is True:
			path = os.path.join('/media/hdd')
		else:
			path = os.path.join('/media/net', sharename)

		try:
			mounted = mountedFilesystems()
		except OSError as err:
			self.MountStateError(err, callback)
			return
		if data['mountusing'] == 'autofs':
			if mounted.get('/media/autofs') == 'autofs':
				if sharename in self.automounts:
					self.automounts[sharename]['isMounted'] = path in mounted
					desc = sharename
					harddiskmanager.addMountedPartition(sharepath, desc)
				if data['hdd_replacement'] == 'True' or data['hdd_replacement'] is True:
					try:
						if not os.path.lexists(hdd_dir):
							os.symlink(path, hdd_dir)
						elif not os.path.islink(hdd_dir) or os.readlink(hdd_dir) != path:
							print("[NetworkBrowser] /media/hdd is already in use")
							self.mountFailures = True
					except OSError as err:
						print("[NetworkBrowser] Unable to prepare /media/hdd: %s" % err)
						self.mountFailures = True
			elif sharename in self.automounts:
				self.automounts[sharename]['isMounted'] = False
				if data['active'] in ('True', True):
					self.mountFailures = True
		elif mounted.get(path) in ('nfs', 'nfs4', 'cifs', 'smb3'):
			if sharename in self.automounts:
				self.automounts[sharename]['isMounted'] = True
				desc = sharename
				harddiskmanager.addMountedPartition(path, desc)
		else:
			if sharename in self.automounts:
				self.automounts[sharename]['isMounted'] = False
			if path not in mounted:
				harddiskmanager.removeMountedPartition(path)
			if data['active'] in ('True', True):
				self.mountFailures = True
		if self.checkList:
			# Go to next item in list...
			self.CheckMountPoint(self.checkList.pop(), callback, restart)
		if self.MountConsole:
			if len(self.MountConsole.appContainers) == 0:
				if callback is not None:
					self.callback = callback
					self.timer.startLongTimer(1)

	def MountStateError(self, error, callback):
		print("[NetworkBrowser] Unable to read mounted filesystems: %s" % error)
		self.mountFailures = True
		self.checkList = []
		if callback is not None:
			callback(False)

	def mountTimeout(self):
		self.timer.stop()
		if self.MountConsole:
			if len(self.MountConsole.appContainers) == 0:
				if self.callback is not None:
					self.callback(not self.mountFailures)
		elif self.removeConsole:
			if len(self.removeConsole.appContainers) == 0:
				if self.callback is not None:
					self.callback(True)

	def getMountsList(self):
		return self.automounts

	def getMountsAttribute(self, mountpoint, attribute):
		if mountpoint in self.automounts:
			if attribute in self.automounts[mountpoint]:
				return self.automounts[mountpoint][attribute]
		return None

	def setMountsAttribute(self, mountpoint, attribute, value):
		if mountpoint in self.automounts:
			self.automounts[mountpoint][attribute] = value

	def removeEntryFromFile(self, entry, filename, separator=None):
		if os.path.exists(filename):
			f = open(filename)
			tmpfile = open(filename + '.tmp', 'w')
			tmpfile.writelines([line for line in f.readlines() if entry not in line.split(separator)])
			tmpfile.close()
			f.close()
			os.rename(filename + '.tmp', filename)

	def escape(self, data):
		return data.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;').replace("'", '&#39;')

	def generateMountXML(self, sharedata):
		res = []
		mounttype = self.escape(sharedata['mounttype'])
		mountusing = self.escape(sharedata['mountusing'])
		if mountusing != 'old_enigma2':
			res.append('<' + mountusing + '>\n')
		res.append(' <' + mounttype + '>\n')
		res.append('  <mount>\n')
		res.append('   <active>' + self.escape(str(sharedata['active'])) + '</active>\n')
		res.append('   <hdd_replacement>' + self.escape(str(sharedata['hdd_replacement'])) + '</hdd_replacement>\n')
		res.append('   <ip>' + self.escape(sharedata['ip']) + '</ip>\n')
		res.append('   <sharename>' + self.escape(sharedata['sharename']) + '</sharename>\n')
		res.append('   <sharedir>' + self.escape(sharedata['sharedir']) + '</sharedir>\n')
		res.append('   <options>' + self.escape(sharedata['options']) + '</options>\n')
		if mounttype == 'cifs':
			res.append("   <username>" + self.escape(sharedata['username']) + "</username>\n")
			res.append("   <password>" + self.escape(sharedata['password']) + "</password>\n")
		res.append('  </mount>\n')
		res.append(' </' + mounttype + '>\n')
		if mountusing != 'old_enigma2':
			res.append('</' + mountusing + '>\n')
		return res

	def writeMountsConfig(self):
		# Generate List in RAM
		_list = ['<?xml version="1.0" ?>\n<mountmanager>\n']
		for sharename, sharedata in list(self.automounts.items()):
			mounttype = sharedata['mounttype']
			mountusing = sharedata['mountusing']

			if sharedata['hdd_replacement'] == 'True' or sharedata['hdd_replacement'] is True:  # hdd replacement hack
				path = os.path.join('/media/hdd')
				sharepath = os.path.join('/media/net', sharedata['sharename'])
			else:
				path = os.path.join('/media/net', sharedata['sharename'])
				sharepath = ""

			sharetemp = None
			if mounttype == 'nfs':
				sharetemp = sharedata['ip'] + ':/' + sharedata['sharedir']
				self.removeEntryFromFile(sharetemp + '\n', '/etc/auto.network', ' ')
				self.removeEntryFromFile(sharetemp, '/etc/fstab')
			elif mounttype == 'cifs':
				sharetemp = '//' + sharedata['ip'] + '/' + sharedata['sharedir']
				self.removeEntryFromFile(":" + sharetemp + '\n', '/etc/auto.network', ' ')
				self.removeEntryFromFile(sharetemp, '/etc/fstab')

			_list += self.generateMountXML(sharedata)
			if mountusing == 'autofs':
				if sharedata['active'] == True or sharedata['active'] == 'True':
					out = open('/etc/auto.network', 'a')
					if mounttype == 'nfs':
						line = sharedata['sharename'] + ' -fstype=' + mounttype + ',' + self.sanitizeOptions(sharedata['options'], autofs=True) + ' ' + sharedata['ip'] + ':/' + sharedata['sharedir'] + '\n'
					elif sharedata['mounttype'] == 'cifs':
						tmpusername = sharedata['username'].replace(" ", "\\ ")
						tmppassword = sharedata['password'].replace(" ", "\\ ")
						tmpaddress = sharedata['ip']
						line = sharedata['sharename'] + ' -fstype=' + mounttype + ',user=' + tmpusername + ',pass=' + tmppassword + ',' + self.sanitizeOptions(sharedata['options'], cifs=True, autofs=True) + ' ://' + tmpaddress + '/' + sharedata['sharedir'] + '\n'
					out.write(line)
					out.close()
			elif mountusing == 'fstab':
				if sharedata['active'] == True or sharedata['active'] == 'True':
					out = open('/etc/fstab', 'a')
					if sharedata['mounttype'] == 'nfs':
						line = sharedata['ip'] + ':/' + sharedata['sharedir'] + ' ' + path + ' ' + 'nfs nolock,rsize=8192,wsize=8192\n'
					elif sharedata['mounttype'] == 'cifs':
						line = '//' + sharedata['ip'] + '/' + sharedata['sharedir'] + '\t' + path + '\tcifs\tuser=' + sharedata['username'] + ',pass=' + sharedata['password'] + ',_netdev,' + self.sanitizeOptions(sharedata['options'], cifs=True, fstab=True) + '\t0 0\n'
					out.write(line)
					out.close()

		# Close Mountmanager Tag
		_list.append('</mountmanager>\n')

		# Try Saving to Flash
		try:
			f = open(XML_FSTAB, "w")
			f.writelines(_list)
			f.close()
			# print "[NetworkBrowser] Saving Mounts List:"
		except Exception as e:
			print("[NetworkBrowser] Error Saving Mounts List:", e)

	def stopMountConsole(self):
		if self.MountConsole is not None:
			self.MountConsole = None

	def removeMount(self, mountpoint, callback=None):
# 		print "[NetworkBrowser] removing mount: ",mountpoint
		self.mountFailures = False
		self.newautomounts = {}
		for sharename, sharedata in list(self.automounts.items()):
			sharepath = os.path.join('/media/net', sharedata['sharename'])
			if sharedata['mountusing'] == 'autofs':
				sharepath = os.path.join('/media/autofs', sharedata['sharename'])
				path = os.path.join('/media/autofs', sharedata['sharename'])
				if sharedata['hdd_replacement'] == 'True' or sharedata['hdd_replacement'] is True:
					if os.path.islink('/media/hdd'):
						if os.readlink('/media/hdd') == path:
							os.unlink('/media/hdd')
			elif sharedata['hdd_replacement'] == 'True' or sharedata['hdd_replacement'] is True:
				path = os.path.join('/media/hdd')
			else:
				path = os.path.join('/media/net', sharedata['sharename'])
			if sharename is not mountpoint.strip():
				self.newautomounts[sharename] = sharedata
			if sharedata['mounttype'] == 'nfs':
				sharetemp = sharedata['ip'] + ':/' + sharedata['sharedir']
			elif sharedata['mounttype'] == 'cifs':
				sharetemp = '://' + sharedata['ip'] + '/' + sharedata['sharedir']
			if sharetemp:
				self.removeEntryFromFile(sharetemp + '\n', '/etc/auto.network', ' ')
				self.removeEntryFromFile(sharetemp, '/etc/fstab')
		self.automounts.clear()
		self.automounts = self.newautomounts
		if not self.removeConsole:
			self.removeConsole = Console()
		command = []
		autofsstop = None
		if sharedata['mountusing'] == 'autofs':
			command.append("/etc/init.d/autofs stop")
			command.append("sleep 2")
			command.append("/etc/init.d/autofs start")
		else:
			command.append('umount -fl ' + path)
# 		print "[NetworkBrowser] UMOUNT-CMD--->",umountcmd
		self.removeConsole.eBatch(command, self.removeMountPointFinished, [path, callback], debug=True)

	def removeMountPointFinished(self, extra_args):
		(path, callback) = extra_args
		if os.path.exists(path):
			if not os.path.ismount(path):
				try:
					os.rmdir(path)
					harddiskmanager.removeMountedPartition(path)
				except Exception as ex:
					print("Failed to remove", path, "Error:", ex)
		if self.removeConsole:
			if len(self.removeConsole.appContainers) == 0:
				if callback is not None:
					self.callback = callback
					self.timer.startLongTimer(1)


iAutoMount = AutoMount()
