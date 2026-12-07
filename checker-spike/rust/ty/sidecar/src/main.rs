//! The ty core as a sidecar binary (see `checker_spike_contract`).

fn main() -> std::io::Result<()> {
    checker_spike_contract::serve::<ty_core::TyCore>()
}
