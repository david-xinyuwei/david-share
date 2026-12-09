	.amdgcn_target "amdgcn-amd-amdhsa-unknown-gfx942"
	.amdhsa_code_object_version 6
	.text
	.globl	gemm_v0_0
	.p2align	8
	.type	gemm_v0_0,@function
gemm_v0_0:
	s_load_dwordx2 s[2:3], s[0:1], 0x0
	s_load_dwordx2 s[4:5], s[0:1], 0x18
	s_load_dwordx2 s[6:7], s[0:1], 0x30
	v_and_b32_e32 v1, 15, v0
	v_lshlrev_b32_e32 v2, 6, v1
	v_and_or_b32 v2, v0, 48, v2
	s_waitcnt lgkmcnt(0)
	global_load_dwordx4 v[4:7], v2, s[2:3]
	global_load_dwordx4 v[8:11], v2, s[4:5]
	global_load_dwordx4 v[12:15], v2, s[2:3] offset:1024
	global_load_dwordx4 v[16:19], v2, s[4:5] offset:1024
	s_movk_i32 s0, 0x600
	v_lshlrev_b32_e32 v0, 5, v0
	v_lshlrev_b32_e32 v1, 2, v1
	v_and_or_b32 v0, v0, s0, v1
	s_waitcnt vmcnt(2)
	v_mfma_f32_16x16x16_bf16 a[0:3], v[4:5], v[8:9], 0
	s_waitcnt vmcnt(0)
	v_mfma_f32_16x16x16_bf16 a[4:7], v[4:5], v[16:17], 0
	v_mfma_f32_16x16x16_bf16 a[8:11], v[12:13], v[8:9], 0
	v_mfma_f32_16x16x16_bf16 a[12:15], v[12:13], v[16:17], 0
	v_mfma_f32_16x16x16_bf16 a[0:3], v[6:7], v[10:11], a[0:3]
	v_mfma_f32_16x16x16_bf16 a[4:7], v[6:7], v[18:19], a[4:7]
	v_mfma_f32_16x16x16_bf16 a[8:11], v[14:15], v[10:11], a[8:11]
	v_mfma_f32_16x16x16_bf16 a[12:15], v[14:15], v[18:19], a[12:15]
	s_nop 3
	global_store_dword v0, a0, s[6:7]
	global_store_dword v0, a1, s[6:7] offset:128
	global_store_dword v0, a2, s[6:7] offset:256
	global_store_dword v0, a3, s[6:7] offset:384
	global_store_dword v0, a4, s[6:7] offset:64
	global_store_dword v0, a5, s[6:7] offset:192
	global_store_dword v0, a6, s[6:7] offset:320
	global_store_dword v0, a7, s[6:7] offset:448
	global_store_dword v0, a8, s[6:7] offset:2048
	global_store_dword v0, a9, s[6:7] offset:2176
	global_store_dword v0, a10, s[6:7] offset:2304
	global_store_dword v0, a11, s[6:7] offset:2432
	global_store_dword v0, a12, s[6:7] offset:2112
	global_store_dword v0, a13, s[6:7] offset:2240
	global_store_dword v0, a14, s[6:7] offset:2368
	global_store_dword v0, a15, s[6:7] offset:2496
	s_endpgm
.Lfunc_end0:
	.size	gemm_v0_0, .Lfunc_end0-gemm_v0_0
	.section	.rodata,"a",@progbits
	.p2align	6, 0x0
	.amdhsa_kernel gemm_v0_0
		.amdhsa_group_segment_fixed_size 0
		.amdhsa_private_segment_fixed_size 0
		.amdhsa_kernarg_size 72
		.amdhsa_user_sgpr_count 2
		.amdhsa_user_sgpr_dispatch_ptr 0
		.amdhsa_user_sgpr_queue_ptr 0
		.amdhsa_user_sgpr_kernarg_segment_ptr 1
		.amdhsa_user_sgpr_dispatch_id 0
		.amdhsa_user_sgpr_kernarg_preload_length 0
		.amdhsa_user_sgpr_kernarg_preload_offset 0
		.amdhsa_user_sgpr_private_segment_size 0
		.amdhsa_uses_dynamic_stack 0
		.amdhsa_enable_private_segment 0
		.amdhsa_system_sgpr_workgroup_id_x 1
		.amdhsa_system_sgpr_workgroup_id_y 0
		.amdhsa_system_sgpr_workgroup_id_z 0
		.amdhsa_system_sgpr_workgroup_info 0
		.amdhsa_system_vgpr_workitem_id 0
		.amdhsa_next_free_vgpr 36
		.amdhsa_next_free_sgpr 8
		.amdhsa_accum_offset 20
		.amdhsa_reserve_vcc 0
		.amdhsa_float_round_mode_32 0
		.amdhsa_float_round_mode_16_64 0
		.amdhsa_float_denorm_mode_32 3
		.amdhsa_float_denorm_mode_16_64 3
		.amdhsa_dx10_clamp 1
		.amdhsa_ieee_mode 1
		.amdhsa_fp16_overflow 0
		.amdhsa_tg_split 0
		.amdhsa_exception_fp_ieee_invalid_op 0
		.amdhsa_exception_fp_denorm_src 0
		.amdhsa_exception_fp_ieee_div_zero 0
		.amdhsa_exception_fp_ieee_overflow 0
		.amdhsa_exception_fp_ieee_underflow 0
		.amdhsa_exception_fp_ieee_inexact 0
		.amdhsa_exception_int_div_zero 0
	.end_amdhsa_kernel
	.text

	.set .Lgemm_v0_0.num_vgpr, 20
	.set .Lgemm_v0_0.num_agpr, 16
	.set .Lgemm_v0_0.numbered_sgpr, 8
	.set .Lgemm_v0_0.num_named_barrier, 0
	.set .Lgemm_v0_0.private_seg_size, 0
	.set .Lgemm_v0_0.uses_vcc, 0
	.set .Lgemm_v0_0.uses_flat_scratch, 0
	.set .Lgemm_v0_0.has_dyn_sized_stack, 0
	.set .Lgemm_v0_0.has_recursion, 0
	.set .Lgemm_v0_0.has_indirect_call, 0
	.p2alignl 6, 3212836864
	.fill 256, 4, 3212836864
	.section	.AMDGPU.gpr_maximums,"",@progbits
	.set amdgpu.max_num_vgpr, 0
	.set amdgpu.max_num_agpr, 0
	.set amdgpu.max_num_sgpr, 0
	.set amdgpu.max_num_named_barrier, 0
	.text
	.section	".note.GNU-stack","",@progbits
	.amdgpu_metadata
---
amdhsa.kernels:
  - .agpr_count:     16
    .args:
      - .address_space:  global
        .offset:         0
        .size:           8
        .value_kind:     global_buffer
      - .offset:         8
        .size:           16
        .value_kind:     by_value
      - .address_space:  global
        .offset:         24
        .size:           8
        .value_kind:     global_buffer
      - .offset:         32
        .size:           16
        .value_kind:     by_value
      - .address_space:  global
        .offset:         48
        .size:           8
        .value_kind:     global_buffer
      - .offset:         56
        .size:           16
        .value_kind:     by_value
    .group_segment_fixed_size: 0
    .kernarg_segment_align: 8
    .kernarg_segment_size: 72
    .max_flat_workgroup_size: 64
    .name:           gemm_v0_0
    .private_segment_fixed_size: 0
    .reqd_workgroup_size:
      - 64
      - 1
      - 1
    .sgpr_count:     14
    .sgpr_spill_count: 0
    .symbol:         gemm_v0_0.kd
    .uniform_work_group_size: 1
    .uses_dynamic_stack: false
    .vgpr_count:     36
    .vgpr_spill_count: 0
    .wavefront_size: 64
amdhsa.target:   amdgcn-amd-amdhsa-unknown-gfx942
amdhsa.version:
  - 1
  - 2
...

	.end_amdgpu_metadata
