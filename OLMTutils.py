import socket, os, sys, re, glob
import csv
import subprocess
import numpy as np

#Function to return default directories for supported machines
def get_machine_info(machine_name=''):
    queue = ''
    project = ''
    hostname = ''
    apptainer_bind = ''
    machine_name = str(machine_name).strip()
    if (machine_name == '' or machine_name.lower() == 'auto'):
        if ('HOSTNAME' in os.environ):
            machine_name=os.environ['HOSTNAME']
        else:
            result = subprocess.run(['hostname'], capture_output=True, text=True)
            machine_name = result.stdout.strip()
    if ('baseline' in machine_name):
        rootdir = '/gpfs/wolf2/cades/cli185/scratch/'+os.environ['USER']
        inputdata = '/gpfs/wolf2/cades/cli185/world-shared/e3sm/inputdata/'
        machine = 'cades-baseline'
        hostname = 'baseline.ccs.ornl.gov'
        queue = 'batch'
        project = 'CLI185'
        apptainer_bind = '/gpfs/wolf2'
    elif ('cades' in machine_name):
        rootdir = '/lustre/or-scratch/cades-ccsi/'+os.environ['USER']
        inputdata = '/lustre/or-scratch/cades-ccsi/proj-shared/project_acme/e3sm_inputdata/'
        machine = 'cades'
        hostname = 'or-login.ornl.gov'
        queue = 'batch'
        apptainer_bind = '/lustre/or-scratch'
    elif ('pflogin' in machine_name or 'pathfinder' in machine_name):
        rootdir = '/scratch/hpcl-cli185/'+os.environ['USER']
        inputdata = '/projects/hpcl-cli185/world-shared/e3sm/inputdata/'
        machine = 'pathfinder'
        hostname = 'pflogin.ornl.gov'
        queue = 'normal'
        apptainer_bind = '/projects/hpcl-cli185'
    elif  ('chrlogin' in machine_name or 'chrysalis' in machine_name):
        rootdir = '/lcrc/group/e3sm/'+os.environ['USER']+'/scratch'
        inputdata = '/lcrc/group/e3sm/ccsm-data/inputdata'
        machine = 'chrysalis'
        hostname = 'chrysalis.lcrc.anl.gov'
        queue = 'compute'
        project = 'e3sm'
    elif ('pm-cpu' in machine_name or 'login' in machine_name):
        rootdir = os.environ['SCRATCH']
        inputdata = '/global/cfs/cdirs/e3sm/inputdata'
        machine = 'pm-cpu'
        hostname = 'saul-p1.nersc.gov'
        queue = 'regular'
        project = 'e3sm'
    elif ('ubuntu' in machine_name or 'linux-generic' in machine_name):
        rootdir = os.environ['HOME']+'/models'
        inputdata = rootdir + '/inputdata'
        machine = 'linux-generic'
    else:
        if (not 'docker' in machine_name):
            print('Machine not detected.  Assuming docker')
        rootdir = '/output'
        inputdata = '/inputdata'
        machine = 'docker'
    return machine, rootdir, inputdata, queue, project, hostname, apptainer_bind

def pathfinder_compute_node_error(machine, configured_machine_name=''):
    configured_machine_name = configured_machine_name.lower()
    current_host = socket.gethostname()
    current_host_lower = current_host.lower()
    pathfinder_requested = (
        machine == 'pathfinder' or
        'pathfinder' in configured_machine_name or
        'pflogin' in configured_machine_name
    )
    pathfinder_runtime = (
        'pathfinder' in current_host_lower or
        'pflogin' in current_host_lower or
        os.path.exists('/projects/hpcl-cli185')
    )
    if (not pathfinder_requested and not pathfinder_runtime):
        return

    slurm_vars = ['SLURM_JOB_ID', 'SLURM_JOBID', 'SLURM_NODELIST', 'SLURM_JOB_NODELIST']
    in_slurm_allocation = any(os.environ.get(var, '') != '' for var in slurm_vars)
    host_is_login = 'pflogin' in current_host_lower

    if (in_slurm_allocation and not host_is_login):
        job_id = os.environ.get('SLURM_JOB_ID', os.environ.get('SLURM_JOBID', 'unknown'))
        raise RuntimeError(
            'elm_olmt.py should be run from a Pathfinder login node, not from a '
            'compute node. Current host: '+current_host+'. Slurm job: '+job_id+
            '. Start OLMT on pflogin and let OLMT submit/build jobs through Slurm.'
        )

#Function to get the available site groups
def get_sitegroups(inputdata, sftp=None):
    PTCLM = inputdata + '/lnd/clm2/PTCLM'
    pattern = os.path.join(PTCLM, "*_sitedata.*")
    prefixes = []

    if sftp is not None:
        # Remote: use sftp.listdir to get files
        try:
            files = sftp.listdir(PTCLM)
            for file in files:
                if "_sitedata" in file:
                    prefix = file.split("_sitedata")[0]
                    prefixes.append(prefix)
        except Exception as e:
            print(f"Error reading remote PTCLM directory: {e}")
    else:
        # Local: use glob
        files = glob.glob(pattern)
        for file in files:
            basename = os.path.basename(file)
            if "_sitedata" in basename:
                prefix = basename.split("_sitedata")[0]
                prefixes.append(prefix)
    return prefixes


def get_site_info(inputdata, sitegroup='AmeriFlux', sftp=None, use_crop=False, npfts=None):
    base = inputdata + '/lnd/clm2/PTCLM/'
    siteinfo = {}
    # Helper to read lines from local or remote file
    def readlines(path):
        if sftp is not None:
            with sftp.open(path, 'r') as f:
                return f.readlines()
        else:
            with open(path, 'r') as f:
                return f.readlines()

    def csv_rows(lines):
        return [row for row in csv.reader(lines, skipinitialspace=True) if row]

    def row_dict(header, fields):
        return {
            header[i].strip().lower(): fields[i].strip()
            for i in range(min(len(header), len(fields)))
        }

    def first_field(row, names, default=''):
        for name in names:
            key = name.lower()
            if key in row and row[key] != '':
                return row[key]
        return default

    # sitedata
    sitedata_path = base + sitegroup + '_sitedata.txt'
    lines = readlines(sitedata_path)
    rows = csv_rows(lines)
    if npfts is not None:
        npfts = int(npfts)
    elif(use_crop):
        npfts = 15
    elif sitegroup.lower() in ('peatlands', 'fluxnet_shuttle_peatlands'):
        npfts = 22
    else:
        npfts = 17
    header = [field.strip().lower() for field in rows[0]] if rows else []
    header_format = 'lon' in header and 'lat' in header
    for fields in rows[1:]:
        if len(fields) < 6:
            continue
        if header_format:
            row = row_dict(header, fields)
            sitename = first_field(row, ['site_code', 'site', 'sitename', 'site_name'])
            lon = first_field(row, ['lon', 'longitude'])
            lat = first_field(row, ['lat', 'latitude'])
            elev = first_field(row, ['elev', 'elevation'])
        else:
            sitename = fields[0].strip()
            lon = fields[3].strip()
            lat = fields[4].strip()
            elev = fields[5].strip()
        siteinfo[sitename] = {}
        siteinfo[sitename]['lon'] = float(lon)
        siteinfo[sitename]['lat'] = float(lat)
        siteinfo[sitename]['elev'] = float(elev)
        siteinfo[sitename]['PCT_NAT_PFT'] = np.zeros([npfts], float)
        siteinfo[sitename]['PCT_SAND'] = -999
        siteinfo[sitename]['PCT_CLAY'] = -999
        siteinfo[sitename]['topounit'] = -1
        if(use_crop):
            siteinfo[sitename]['PCT_CFT'] = np.zeros([36],float)

    # pftdata
    pftdata_path = base + sitegroup + '_pftdata.txt'
    lines = readlines(pftdata_path)
    rows = csv_rows(lines)
    pft_header = [field.strip().lower() for field in rows[0]] if rows else []
    header_has_topounit = (
        len(pft_header) > 1 and
        pft_header[1] in ['topounit', 'topo_unit', 'topoindex', 'topo_index']
    )
    for fields in rows[1:]:
        fields = [field.strip() for field in fields]
        sitename = fields[0]
        if sitename not in siteinfo:
            continue
        pair_start = 1
        if len(fields) > 1 and len(fields[1]) > 0 and (
                header_has_topounit or (len(fields) - 1) % 2 == 1):
            try:
                siteinfo[sitename]['topounit'] = int(fields[1])
                pair_start = 2
            except ValueError:
                pair_start = 1
        for p in range(0, 5):
            pct_idx = pair_start + p * 2
            pft_idx = pct_idx + 1
            if pft_idx >= len(fields):
                continue
            ppct = float(fields[pct_idx])
            pindex = int(fields[pft_idx])
            if ppct > 0:
                #siteinfo[sitename]['PCT_NAT_PFT'][pindex] = ppct
                if(use_crop):
                    if (pindex < 15):
                        siteinfo[sitename]['PCT_NAT_PFT'][pindex] = ppct
                    else:
                        siteinfo[sitename]['PCT_CFT'][pindex - 15] = ppct
                else:
                    if pindex >= len(siteinfo[sitename]['PCT_NAT_PFT']):
                        raise IndexError(
                            f"PFT index {pindex} in {pftdata_path} exceeds "
                            f"natpft count {len(siteinfo[sitename]['PCT_NAT_PFT'])}"
                        )
                    siteinfo[sitename]['PCT_NAT_PFT'][pindex] = ppct

    # soildata
    soildata_path = base + sitegroup + '_soildata.txt'
    lines = readlines(soildata_path)
    rows = csv_rows(lines)
    header = [field.strip().lower() for field in rows[0]] if rows else []
    header_format = 'site_code' in header and 'layer_sand%' in header and 'layer_clay%' in header
    for fields in rows[1:]:
        if header_format:
            row = row_dict(header, fields)
            sitename = first_field(row, ['site_code', 'site', 'sitename', 'site_name'])
            sand = first_field(row, ['layer_sand%', 'pct_sand', 'sand'])
            clay = first_field(row, ['layer_clay%', 'pct_clay', 'clay'])
        else:
            if len(fields) < 6:
                continue
            sitename = fields[0].strip()
            sand = fields[4].strip()
            clay = fields[5].strip()
        if sitename not in siteinfo:
            continue
        siteinfo[sitename]['PCT_SAND'] = float(sand)
        siteinfo[sitename]['PCT_CLAY'] = float(clay)

    #Land use change information
    for sitename in siteinfo.keys():
        landuse_path = base + sitename + '_dynpftdata.txt'
        if os.path.exists(landuse_path):
            lines = readlines(landuse_path)
            snum = 0
            siteinfo[sitename]['transitions'] = {}
            for s in lines:
                if snum > 0:
                    trans_year = s.split(',')[0]
                    siteinfo[sitename]['transitions'][trans_year] = {}
                    siteinfo[sitename]['transitions'][trans_year]['PCT_NAT_PFT'] = np.zeros([npfts], float)
                    for p in range(0, 5):
                        pindex = int(s[:-1].split(',')[p * 2 + 2])
                        ppct = float(s[:-1].split(',')[p * 2 + 1])
                        harvpct = float(s[:-1].split(',')[11])
                        if ppct > 0:
                            if(use_crop):
                                if (pindex < 15):
                                    siteinfo[sitename]['transitions'][trans_year]['PCT_NAT_PFT'][pindex] = ppct
                                else:
                                    siteinfo[sitename]['transitions'][trans_year]['PCT_CFT'][pindex - 15] = ppct
                            else:
                                if pindex >= len(siteinfo[sitename]['transitions'][trans_year]['PCT_NAT_PFT']):
                                    raise IndexError(
                                        f"PFT index {pindex} in {landuse_path} exceeds "
                                        f"natpft count {len(siteinfo[sitename]['transitions'][trans_year]['PCT_NAT_PFT'])}"
                                    )
                                siteinfo[sitename]['transitions'][trans_year]['PCT_NAT_PFT'][pindex] = ppct
                        siteinfo[sitename]['transitions'][trans_year]['HARVEST'] = harvpct
                snum += 1
        else:
            siteinfo[sitename]['transitions'] = {}
    


    return siteinfo

def get_point_list(fname):
    myfile = open(fname, 'r')
    snum=0
    points=[]
    for s in myfile:
        if snum == 0:
            header=s.split(',')
            #header=re.split(r'[,\s\t]+', s)
            hnum=0
            for h in header:
                if ('lat' in h):
                    latcol=hnum
                if ('lon' in h):
                    loncol=hnum
                hnum=hnum+1
        else:
            line=s.split(',') #line=re.split(r'[,\s\t]+', s)
            points.append((float(line[latcol]),float(line[loncol])))
        snum=snum+1
    return points
#TODO:  Function to return met data path for various options

def get_default_diag_vars(nutrients, use_fates):
    if (use_fates):
        if (nutrients == 'none'):
            return ['FATES_LAI','FATES_GPP','TLAI','FATES_AUTORESP','QVEGT','QVEGE','QSOIL','EFLX_LH_TOT','FSH','QRUNOFF','QDRAI','QOVER']
        else:
            return ['NEE','FATES_NEP','TLAI','FATES_NPP','FATES_GPP','FATES_VEGC','FATES_VEGC_ABOVEGROUND',\
                    'TOTSOMC','TOTLITC','TOTECOSYSC',\
                    'QVEGT','QVEGE','EFLX_LH_TOT','QOVER','QSOIL','QDRAI','QRUNOFF','FSH','SNOWDP','ZWT',\
                    'FATES_EXCESS_RESP','FATES_AUTORESP','FATES_HET_RESP','FATES_NO3UPTAKE','FATES_NH4UPTAKE','FATES_NDEMAND','FATES_PUPTAKE','FATES_PDEMAND',\
                    'FATES_STOREC','FATES_STOREN','FATES_STOREP','NDEP_TO_SMINN','NFIX_TO_SMINN']
    else:
        if (nutrients == 'none'):
            return ['TLAI','FPSN','QVEGT','QVEGE','QSOIL','EFLX_LH_TOT','FSH','SNOWDP','QRUNOFF','QDRAI','QOVER']
        else:
            return ['NEE','NBP','TLAI','TOTSOMC','CWDC','TOTLITC','TOTECOSYSC','NPP','GPP','QVEGT','QVEGE','EFLX_LH_TOT','TOTVEGC_ABG',\
                    'TOTVEGC','QOVER','QSOIL','XR','ER','AR','HR','FSH','SNOWDP','ZWT','CPOOL','NPOOL','PPOOL','FPG','FPI','NDEP_TO_SMINN', \
                    'NFIX_TO_SMINN','NEP','QDRAI','QRUNOFF']

def docker_to_host_path(path):
    # Only translate if path starts with /inputdata
    if path.startswith("/inputdata"):
        return path.replace("/inputdata", "/Users/zdr/models/inputdata", 1)
    return path
