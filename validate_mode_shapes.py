"""Numerical verification of analytic mode shapes at roots produced by plate.solve."""
import numpy as np

from mode_shapes import displacement_shape
from plate import PRESETS, solve


def run():
    count = 0
    skipped_near_zero = 0
    worst_traction = (0.0, '')
    worst_phase = (0.0, '')
    for material, params in PRESETS.items():
        for d_mm in (1.5, 2.0):
            data = solve(params, d_mm, 3.0, cp_max=0)
            for mode, (k_values, frequencies, _) in data.items():
                for index in sorted(set((1, len(k_values) // 3, len(k_values) // 2,
                                         max(1, len(k_values) - 2)))):
                    if index >= len(k_values):
                        continue
                    if frequencies[index] < 1e-4:
                        skipped_near_zero += 1
                        continue
                    shape = displacement_shape(params, d_mm, k_values[index],
                                               frequencies[index], mode)
                    label = f'{material} {mode} d={d_mm} index={index}'
                    assert all(np.all(np.isfinite(v)) for v in shape['components'].values()), label
                    assert max(np.max(np.abs(v)) for v in shape['components'].values()) == 1.0, label
                    assert shape['traction_error'] < 1e-6, (label, shape['traction_error'])
                    assert shape['phase_error'] < 1e-6, (label, shape['phase_error'])
                    if mode.startswith('A'):
                        ux, uz = shape['components']['Ux'], shape['components']['Uz']
                        np.testing.assert_allclose(ux[::-1], -ux, atol=1e-9, err_msg=label)
                        np.testing.assert_allclose(uz[::-1], uz, atol=1e-9, err_msg=label)
                    elif mode.startswith('S') and not mode.startswith('SH'):
                        ux, uz = shape['components']['Ux'], shape['components']['Uz']
                        np.testing.assert_allclose(ux[::-1], ux, atol=1e-9, err_msg=label)
                        np.testing.assert_allclose(uz[::-1], -uz, atol=1e-9, err_msg=label)
                    if shape['traction_error'] > worst_traction[0]:
                        worst_traction = (shape['traction_error'], label)
                    if shape['phase_error'] > worst_phase[0]:
                        worst_phase = (shape['phase_error'], label)
                    count += 1
    print(f'validated mode shapes: {count}')
    print(f'skipped degenerate points below 0.0001 MHz: {skipped_near_zero}')
    print(f'worst relative surface traction: {worst_traction[0]:.6g} ({worst_traction[1]})')
    print(f'worst quadrature residual: {worst_phase[0]:.6g} ({worst_phase[1]})')


if __name__ == '__main__':
    run()
