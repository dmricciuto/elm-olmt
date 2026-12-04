#!/bin/bash -l
set -euo pipefail

old_root=${OLD_ROOT:-/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRMULTICANOPY_FAILURE_DIAG3_20261124_US-SPR_ICB1850CNRDCTCBC_ad_spinup}
new_root=${NEW_ROOT:-/scratch/hpcl-cli185/zdr/e3sm_run/UQ/ensembles/SPRMULTICANOPY_PAIRFIX3_20261124_US-SPR_ICB1850CNRDCTCBC_ad_spinup_restart}

members=(g00001 g00002 g00003)
dates=(0075-01-01-00000 0079-01-01-00000 0011-01-01-00000)

mkdir -p "$new_root"

for index in 0 1 2; do
  member=${members[$index]}
  date=${dates[$index]}
  source_dir=$old_root/$member
  target_dir=$new_root/$member

  if [[ -e "$target_dir" ]]; then
    echo "Refusing to overwrite existing restart test: $target_dir" >&2
    exit 1
  fi
  mkdir -p "$target_dir"
  mkdir -p "$target_dir/timing/checkpoints"

  for name in \
      atm_modelio.nml cpl_modelio.nml esp_modelio.nml glc_modelio.nml \
      iac_modelio.nml ice_modelio.nml lnd_modelio.nml ocn_modelio.nml \
      rof_modelio.nml wav_modelio.nml lnd_in drv_in mosart_in seq_maps.rc \
      domain.nc clm_params.nc CNP_parameters.nc surfdata.nc; do
    cp -p "$source_dir/$name" "$target_dir/$name"
  done

  cp -p "$source_dir"/*".cpl.r.$date.nc" "$target_dir/"
  cp -p "$source_dir"/*".elm.r.$date.nc" "$target_dir/"
  cp -p "$source_dir"/*".elm.rh"*".$date.nc" "$target_dir/"
  # Tapes 0 and 1 use multi-year append files. The history-restart metadata
  # reopens these files on continuation, so copy them rather than linking to
  # the source experiment (which would mutate the original diagnostic run).
  cp -p "$source_dir"/*.elm.h0.0001-01-01-00000.nc "$target_dir/"
  cp -p "$source_dir"/*.elm.h1.0001-01-01-00000.nc "$target_dir/"
  # Tapes 2 and 3 roll every 30 days. Restarting reopens the last file whose
  # timestamp is not later than the checkpoint before creating a new file.
  for tape in 2 3; do
    active_history=
    for history_file in "$source_dir"/*.elm.h${tape}.*.nc; do
      history_date=${history_file##*.elm.h${tape}.}
      history_date=${history_date%.nc}
      if [[ "$history_date" < "$date" || "$history_date" == "$date" ]]; then
        active_history=$history_file
      else
        break
      fi
    done
    if [[ -z "$active_history" ]]; then
      echo "No active h${tape} history file found at $date in $source_dir" >&2
      exit 1
    fi
    cp -p "$active_history" "$target_dir/"
  done
  cp -p "$source_dir/rpointer.drv" "$target_dir/rpointer.drv"
  cp -p "$source_dir/rpointer.lnd" "$target_dir/rpointer.lnd"

  sed -i 's/start_type = "startup"/start_type = "continue"/' "$target_dir/drv_in"
  sed -i 's/stop_n = 100/stop_n = 1/' "$target_dir/drv_in"
done

echo "$new_root"

