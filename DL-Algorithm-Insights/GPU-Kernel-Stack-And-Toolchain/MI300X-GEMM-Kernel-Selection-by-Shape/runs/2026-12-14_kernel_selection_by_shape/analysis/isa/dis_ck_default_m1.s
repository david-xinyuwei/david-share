
analysis/isa/module_gemm_a8w8_blockscale_bpreshuffle_22.hsaco:	file format elf64-amdgpu

Disassembly of section .text:

0000000000009300 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE7ELi256ELi1ELi128ELi128ELi64ELi64ELi128ELi16ELi16ELi16ELi16ELi4ELi1ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE>:
	s_load_dwordx4 s[12:15], s[0:1], 0x10                      // 000000009300: C00A0300 00000010
	s_load_dword s4, s[0:1], 0x40                              // 000000009308: C0020100 00000040
	s_load_dwordx2 s[16:17], s[0:1], 0x80                      // 000000009310: C0060400 00000080
	s_load_dwordx4 s[36:39], s[0:1], 0x58                      // 000000009318: C00A0900 00000058
	s_load_dwordx4 s[8:11], s[0:1], 0x70                       // 000000009320: C00A0200 00000070
	s_getpc_b64 s[6:7]                                         // 000000009328: BE861C00
	s_add_u32 s6, s6, 0xffffddd4                               // 00000000932C: 8006FF06 FFFFDDD4
	s_addc_u32 s7, s7, -1                                      // 000000009334: 8207FF07 FFFFFFFF
	s_load_dword s5, s[6:7], 0x0                               // 00000000933C: C0020143 00000000
	s_waitcnt lgkmcnt(0)                                       // 000000009344: BF8CC07F
	s_add_i32 s33, s12, -1                                     // 000000009348: 8121C10C
	s_cmp_lt_u32 s33, 64                                       // 00000000934C: BF0AC021
	s_mov_b32 s40, 0                                           // 000000009350: BEA80080
	s_cbranch_scc1 35                                          // 000000009354: BF850023 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE7ELi256ELi1ELi128ELi128ELi64ELi64ELi128ELi16ELi16ELi16ELi16ELi4ELi1ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0xe4>
	s_add_i32 s3, s13, -1                                      // 000000009358: 8103C10D
	s_cmp_lt_u32 s3, 64                                        // 00000000935C: BF0AC003
	s_mov_b32 s6, 0                                            // 000000009360: BE860080
	s_cbranch_scc1 112                                         // 000000009364: BF850070 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE7ELi256ELi1ELi128ELi128ELi64ELi64ELi128ELi16ELi16ELi16ELi16ELi4ELi1ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0x228>
	s_add_i32 s3, s12, 63                                      // 000000009368: 8103BF0C
	s_ashr_i32 s6, s3, 31                                      // 00000000936C: 90069F03
	s_lshr_b32 s6, s6, 26                                      // 000000009370: 8F069A06
	s_add_i32 s3, s3, s6                                       // 000000009374: 81030603
	s_ashr_i32 s7, s3, 6                                       // 000000009378: 90078603
	s_add_i32 s3, s13, 63                                      // 00000000937C: 8103BF0D
	s_ashr_i32 s6, s3, 31                                      // 000000009380: 90069F03
	s_lshr_b32 s6, s6, 26                                      // 000000009384: 8F069A06
	s_add_i32 s3, s3, s6                                       // 000000009388: 81030603
	s_ashr_i32 s6, s3, 6                                       // 00000000938C: 90068603
	s_mul_i32 s3, s6, s7                                       // 000000009390: 92030706
	s_add_i32 s19, s3, 7                                       // 000000009394: 81138703
	s_ashr_i32 s18, s19, 31                                    // 000000009398: 90129F13
	s_lshr_b32 s18, s18, 29                                    // 00000000939C: 8F129D12
	s_add_i32 s19, s19, s18                                    // 0000000093A0: 81131213
	s_ashr_i32 s18, s19, 3                                     // 0000000093A4: 90128313
	s_and_b32 s19, s19, -8                                     // 0000000093A8: 8613C813
	s_sub_i32 s19, s3, s19                                     // 0000000093AC: 81931303
	s_add_i32 s19, s19, 8                                      // 0000000093B0: 81138813
	s_ashr_i32 s3, s2, 31                                      // 0000000093B4: 90039F02
	s_lshr_b32 s3, s3, 29                                      // 0000000093B8: 8F039D03
	s_add_i32 s22, s2, s3                                      // 0000000093BC: 81160302
	s_and_b32 s3, s22, -8                                      // 0000000093C0: 8603C816
	s_sub_i32 s21, s2, s3                                      // 0000000093C4: 81950302
	s_cmp_gt_i32 s21, s19                                      // 0000000093C8: BF021315
	s_cbranch_scc1 7                                           // 0000000093CC: BF850007 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE7ELi256ELi1ELi128ELi128ELi64ELi64ELi128ELi16ELi16ELi16ELi16ELi4ELi1ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0xec>
	s_mul_i32 s20, s18, s21                                    // 0000000093D0: 92141512
	s_mov_b64 vcc, exec                                        // 0000000093D4: BEEA017E
	s_ashr_i32 s2, s22, 3                                      // 0000000093D8: 90028316
	s_cbranch_execz 5                                          // 0000000093DC: BF880005 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE7ELi256ELi1ELi128ELi128ELi64ELi64ELi128ELi16ELi16ELi16ELi16ELi4ELi1ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0xf4>
	s_branch 7                                                 // 0000000093E0: BF820007 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE7ELi256ELi1ELi128ELi128ELi64ELi64ELi128ELi16ELi16ELi16ELi16ELi4ELi1ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0x100>
	s_mov_b32 s3, 0                                            // 0000000093E4: BE830080
	s_branch 81                                                // 0000000093E8: BF820051 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE7ELi256ELi1ELi128ELi128ELi64ELi64ELi128ELi16ELi16ELi16ELi16ELi4ELi1ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0x230>
	s_mov_b64 vcc, 0                                           // 0000000093EC: BEEA0180
	s_ashr_i32 s2, s22, 3                                      // 0000000093F0: 90028316
	s_add_i32 s3, s18, -1                                      // 0000000093F4: 8103C112
	s_mul_i32 s3, s3, s21                                      // 0000000093F8: 92031503
	s_add_i32 s20, s19, s3                                     // 0000000093FC: 81140313
	s_abs_i32 s21, s6                                          // 000000009400: BE953006
	v_cvt_f32_u32_e32 v1, s21                                  // 000000009404: 7E020C15
	v_rcp_iflag_f32_e32 v1, v1                                 // 000000009408: 7E024701
	s_add_i32 s18, s20, s2                                     // 00000000940C: 81120214
	s_xor_b32 s2, s18, s6                                      // 000000009410: 88020612
	v_mul_f32_e32 v1, 0x4f7ffffe, v1                           // 000000009414: 0A0202FF 4F7FFFFE
	v_cvt_u32_f32_e32 v1, v1                                   // 00000000941C: 7E020F01
	s_abs_i32 s19, s18                                         // 000000009420: BE933012
	s_sub_i32 s20, 0, s21                                      // 000000009424: 81941580
	s_ashr_i32 s3, s2, 31                                      // 000000009428: 90039F02
	v_readfirstlane_b32 s2, v1                                 // 00000000942C: 7E040501
	s_mul_i32 s20, s20, s2                                     // 000000009430: 92140214
	s_mul_hi_u32 s20, s2, s20                                  // 000000009434: 96141402
	s_add_i32 s2, s2, s20                                      // 000000009438: 81021402
	s_mul_hi_u32 s2, s19, s2                                   // 00000000943C: 96020213
	s_mul_i32 s20, s2, s21                                     // 000000009440: 92141502
	s_add_i32 s22, s2, 1                                       // 000000009444: 81168102
	s_sub_i32 s19, s19, s20                                    // 000000009448: 81931413
	s_sub_i32 s20, s19, s21                                    // 00000000944C: 81941513
	s_cmp_ge_u32 s19, s21                                      // 000000009450: BF091513
	s_cselect_b32 s2, s22, s2                                  // 000000009454: 85020216
	s_cselect_b32 s20, s20, s19                                // 000000009458: 85141314
	s_add_i32 s19, s2, 1                                       // 00000000945C: 81138102
	s_cmp_ge_u32 s20, s21                                      // 000000009460: BF091514
	s_cselect_b32 s19, s19, s2                                 // 000000009464: 85130213
	s_lshr_b32 s2, s7, 30                                      // 000000009468: 8F029E07
	s_xor_b32 s19, s19, s3                                     // 00000000946C: 88130313
	s_add_i32 s2, s7, s2                                       // 000000009470: 81020207
	s_sub_i32 s3, s19, s3                                      // 000000009474: 81830313
	s_mul_i32 s19, s3, s6                                      // 000000009478: 92130603
	s_sub_i32 s19, s18, s19                                    // 00000000947C: 81931312
	s_and_b32 s18, s2, -4                                      // 000000009480: 8612C402
	s_sub_i32 s2, s7, s18                                      // 000000009484: 81821207
	s_cmp_ge_i32 s3, s18                                       // 000000009488: BF031203
	s_cselect_b32 s18, s2, 4                                   // 00000000948C: 85128402
	s_ashr_i32 s2, s3, 31                                      // 000000009490: 90029F03
	s_lshr_b32 s2, s2, 30                                      // 000000009494: 8F029E02
	s_abs_i32 s21, s18                                         // 000000009498: BE953012
	v_cvt_f32_u32_e32 v1, s21                                  // 00000000949C: 7E020C15
	s_add_i32 s2, s3, s2                                       // 0000000094A0: 81020203
	s_and_b32 s2, s2, -4                                       // 0000000094A4: 8602C402
	s_sub_i32 s2, s3, s2                                       // 0000000094A8: 81820203
	v_rcp_iflag_f32_e32 v1, v1                                 // 0000000094AC: 7E024701
	s_mul_i32 s7, s2, s6                                       // 0000000094B0: 92070602
	s_add_i32 s7, s7, s19                                      // 0000000094B4: 81071307
	s_xor_b32 s6, s7, s18                                      // 0000000094B8: 88061207
	v_mul_f32_e32 v1, 0x4f7ffffe, v1                           // 0000000094BC: 0A0202FF 4F7FFFFE
	v_cvt_u32_f32_e32 v1, v1                                   // 0000000094C4: 7E020F01
	s_ashr_i32 s6, s6, 31                                      // 0000000094C8: 90069F06
	s_abs_i32 s20, s7                                          // 0000000094CC: BE943007
	s_sub_i32 s22, 0, s21                                      // 0000000094D0: 81961580
	v_readfirstlane_b32 s19, v1                                // 0000000094D4: 7E260501
	s_mul_i32 s22, s22, s19                                    // 0000000094D8: 92161316
	s_mul_hi_u32 s22, s19, s22                                 // 0000000094DC: 96161613
	s_add_i32 s19, s19, s22                                    // 0000000094E0: 81131613
	s_mul_hi_u32 s19, s20, s19                                 // 0000000094E4: 96131314
	s_mul_i32 s22, s19, s21                                    // 0000000094E8: 92161513
	s_sub_i32 s20, s20, s22                                    // 0000000094EC: 81941614
	s_add_i32 s23, s19, 1                                      // 0000000094F0: 81178113
	s_sub_i32 s22, s20, s21                                    // 0000000094F4: 81961514
	s_cmp_ge_u32 s20, s21                                      // 0000000094F8: BF091514
	s_cselect_b32 s19, s23, s19                                // 0000000094FC: 85131317
	s_cselect_b32 s22, s22, s20                                // 000000009500: 85161416
	s_add_i32 s20, s19, 1                                      // 000000009504: 81148113
	s_cmp_ge_u32 s22, s21                                      // 000000009508: BF091516
	s_cselect_b32 s19, s20, s19                                // 00000000950C: 85131314
	s_xor_b32 s19, s19, s6                                     // 000000009510: 88130613
	s_sub_i32 s6, s19, s6                                      // 000000009514: 81860613
	s_mul_i32 s18, s6, s18                                     // 000000009518: 92121206
	s_sub_i32 s7, s7, s18                                      // 00000000951C: 81871207
	s_add_i32 s3, s7, s3                                       // 000000009520: 81030307
	s_sub_i32 s2, s3, s2                                       // 000000009524: 81820203
	s_mov_b32 s3, s2                                           // 000000009528: BE830002
	s_mov_b32 s2, s6                                           // 00000000952C: BE820006
	s_add_i32 s6, s13, 15                                      // 000000009530: 81068F0D
	s_add_i32 s7, s14, 63                                      // 000000009534: 8107BF0E
	s_ashr_i32 s18, s7, 31                                     // 000000009538: 90129F07
	s_lshr_b32 s18, s18, 26                                    // 00000000953C: 8F129A12
	s_add_i32 s7, s7, s18                                      // 000000009540: 81071207
	s_ashr_i32 s56, s7, 6                                      // 000000009544: 90388607
	s_ashr_i32 s7, s6, 31                                      // 000000009548: 90079F06
	s_lshr_b32 s7, s7, 26                                      // 00000000954C: 8F079A07
	s_add_i32 s6, s6, s7                                       // 000000009550: 81060706
	s_ashr_i32 s6, s6, 6                                       // 000000009554: 90068606
	s_lshl_b32 s19, s56, 12                                    // 000000009558: 8E138C38
	s_lshl_b32 s20, s56, 10                                    // 00000000955C: 8E148A38
	s_add_i32 s6, s6, -1                                       // 000000009560: 8106C106
	s_mul_i32 s6, s19, s6                                      // 000000009564: 92060613
	s_add_i32 s5, s5, -1                                       // 000000009568: 8105C105
	s_mul_i32 s5, s5, s20                                      // 00000000956C: 92051405
	s_add_i32 s6, s20, s6                                      // 000000009570: 81060614
	s_add_i32 s22, s6, s5                                      // 000000009574: 81160506
	s_add_i32 s5, s14, 0x7f                                    // 000000009578: 8105FF0E 0000007F
	s_ashr_i32 s6, s5, 31                                      // 000000009580: 90069F05
	s_lshr_b32 s6, s6, 25                                      // 000000009584: 8F069906
	s_add_i32 s5, s5, s6                                       // 000000009588: 81050605
	s_ashr_i32 s5, s5, 7                                       // 00000000958C: 90058705
	s_add_i32 s6, s5, -1                                       // 000000009590: 8106C105
	s_mul_i32 s7, s6, s12                                      // 000000009594: 92070C06
	s_add_i32 s7, s33, s7                                      // 000000009598: 81070721
	s_lshl_b32 s7, s7, 2                                       // 00000000959C: 8E078207
	s_add_i32 s18, s13, 0x7f                                   // 0000000095A0: 8112FF0D 0000007F
	s_ashr_i32 s21, s18, 31                                    // 0000000095A8: 90159F12
	s_lshr_b32 s21, s21, 25                                    // 0000000095AC: 8F159915
	s_add_i32 s18, s18, s21                                    // 0000000095B0: 81121512
	s_ashr_i32 s18, s18, 7                                     // 0000000095B4: 90128712
	s_add_i32 s18, s18, -1                                     // 0000000095B8: 8112C112
	s_mul_i32 s18, s18, s5                                     // 0000000095BC: 92120512
	s_add_i32 s6, s6, s18                                      // 0000000095C0: 81061206
	s_lshl_b32 s6, s6, 2                                       // 0000000095C4: 8E068206
	s_lshl_b32 s18, s3, 6                                      // 0000000095C8: 8E128603
	v_and_b32_e32 v75, 7, v0                                   // 0000000095CC: 26960087
	v_lshrrev_b32_e32 v1, 2, v0                                // 0000000095D0: 20020082
	v_and_b32_e32 v36, 62, v1                                  // 0000000095D4: 264802BE
	v_add_u32_e32 v16, s18, v36                                // 0000000095D8: 68204812
	v_lshlrev_b32_e32 v42, 4, v75                              // 0000000095DC: 24549684
	v_mul_lo_u32 v76, v16, s15                                 // 0000000095E0: D285004C 00001F10
	v_add_u32_e32 v45, v76, v42                                // 0000000095E8: 685A554C
	v_lshrrev_b32_e32 v38, 6, v0                               // 0000000095EC: 204C0086
	v_lshlrev_b32_e32 v2, 4, v0                                // 0000000095F0: 24040084
	v_and_b32_e32 v34, 0x3f0, v2                               // 0000000095F4: 264404FF 000003F0
	s_mul_i32 s19, s2, s19                                     // 0000000095FC: 92131302
	v_mul_lo_u32 v2, s20, v38                                  // 000000009600: D2850002 00024C14
	v_or_b32_e32 v2, v2, v34                                   // 000000009608: 28044502
	v_add_u32_e32 v10, s19, v2                                 // 00000000960C: 68140413
	v_and_b32_e32 v43, 15, v0                                  // 000000009610: 2656008F
	v_or_b32_e32 v31, s18, v43                                 // 000000009614: 283E5612
	s_lshr_b32 s18, s2, 31                                     // 000000009618: 8F129F02
	s_add_i32 s18, s2, s18                                     // 00000000961C: 81121202
	s_lshr_b32 s18, s18, 1                                     // 000000009620: 8F128112
	s_mul_i32 s5, s18, s5                                      // 000000009624: 92050512
	s_mul_i32 s18, s15, s33                                    // 000000009628: 9212210F
	s_add_i32 s50, s18, s14                                    // 00000000962C: 81320E12
	s_and_b32 s49, s37, 0xffff                                 // 000000009630: 8631FF25 0000FFFF
	s_mov_b32 s51, 0x20000                                     // 000000009638: BEB300FF 00020000
	s_mov_b32 s48, s36                                         // 000000009640: BEB00024
	v_add_u32_e32 v11, s15, v45                                // 000000009644: 68165A0F
	buffer_load_dwordx4 v[6:9], v45, s[48:51], 0 offen         // 000000009648: E05C1000 800C062D
	buffer_load_dwordx4 v[2:5], v11, s[48:51], 0 offen         // 000000009650: E05C1000 800C020B
	s_and_b32 s25, s39, 0xffff                                 // 000000009658: 8619FF27 0000FFFF
	s_mov_b32 s24, s38                                         // 000000009660: BE980026
	s_mov_b32 s26, s22                                         // 000000009664: BE9A0016
	s_mov_b32 s27, s51                                         // 000000009668: BE9B0033
	buffer_load_dwordx4 v[22:25], v10, s[24:27], 0 offen       // 00000000966C: E05C1000 8006160A
	buffer_load_dwordx4 v[18:21], v10, s[24:27], 0 offen offset:1024// 000000009674: E05C1400 8006120A
	s_add_i32 s26, s7, 4                                       // 00000000967C: 811A8407
	s_and_b32 s45, s11, 0xffff                                 // 000000009680: 862DFF0B 0000FFFF
	s_mov_b32 s44, s10                                         // 000000009688: BEAC000A
	s_mov_b32 s46, s26                                         // 00000000968C: BEAE001A
	s_mov_b32 s47, s51                                         // 000000009690: BEAF0033
	v_lshlrev_b32_e32 v10, 2, v31                              // 000000009694: 24143E82
	buffer_load_dword v15, v10, s[44:47], 0 offen              // 000000009698: E0501000 800B0F0A
	buffer_load_dword v14, v10, s[44:47], 0 offen offset:64    // 0000000096A0: E0501040 800B0E0A
	buffer_load_dword v12, v10, s[44:47], 0 offen offset:128   // 0000000096A8: E0501080 800B0C0A
	buffer_load_dword v13, v10, s[44:47], 0 offen offset:192   // 0000000096B0: E05010C0 800B0D0A
	s_add_i32 s18, s6, 4                                       // 0000000096B8: 81128406
	s_and_b32 s53, s17, 0xffff                                 // 0000000096BC: 8635FF11 0000FFFF
	s_mov_b32 s52, s16                                         // 0000000096C4: BEB40010
	s_mov_b32 s54, s18                                         // 0000000096C8: BEB60012
	s_mov_b32 s55, s51                                         // 0000000096CC: BEB70033
	s_lshl_b32 s11, s5, 2                                      // 0000000096D0: 8E0B8205
	v_mov_b32_e32 v30, s11                                     // 0000000096D4: 7E3C020B
	buffer_load_dword v10, v30, s[52:55], 0 offen              // 0000000096D8: E0501000 800D0A1E
	s_load_dword s39, s[0:1], 0x28                             // 0000000096E0: C00209C0 00000028
	v_and_b32_e32 v40, 6, v1                                   // 0000000096E8: 26500286
	v_xor_b32_e32 v78, v40, v75                                // 0000000096EC: 2A9C9728
	v_lshlrev_b32_e32 v17, 7, v36                              // 0000000096F0: 24224887
	v_lshl_or_b32 v35, v78, 4, v17                             // 0000000096F4: D2000023 0445094E
	v_lshlrev_b32_e32 v17, 7, v43                              // 0000000096FC: 24225687
	v_bfe_u32 v39, v0, 4, 2                                    // 000000009700: D1C80027 02090900
	v_xor_b32_e32 v37, v39, v75                                // 000000009708: 2A4A9727
	v_lshl_or_b32 v74, v37, 4, v17                             // 00000000970C: D200004A 04450925
	s_ashr_i32 s0, s4, 31                                      // 000000009714: 90009F04
	s_lshr_b32 s0, s0, 29                                      // 000000009718: 8F009D00
	s_add_i32 s4, s4, s0                                       // 00000000971C: 81040004
	s_ashr_i32 s41, s4, 3                                      // 000000009720: 90298304
	v_cmp_gt_i32_e64 s[4:5], s14, v42                          // 000000009724: D0C40004 0002540E
	v_cmp_gt_i32_e32 vcc, s12, v16                             // 00000000972C: 7D88200C
	s_and_b64 s[6:7], s[4:5], vcc                              // 000000009730: 86866A04
	s_mov_b32 s28, s36                                         // 000000009734: BE9C0024
	s_mov_b32 s29, s49                                         // 000000009738: BE9D0031
	s_mov_b32 s30, s50                                         // 00000000973C: BE9E0032
	s_mov_b32 s31, s51                                         // 000000009740: BE9F0033
	v_add_u32_e32 v41, 1, v16                                  // 000000009744: 68522081
	v_cmp_gt_i32_e64 s[0:1], s12, v41                          // 000000009748: D0C40000 0002520C
	s_and_b64 s[4:5], s[4:5], s[0:1]                           // 000000009750: 86840004
	s_mov_b32 s23, s51                                         // 000000009754: BE970033
	s_mov_b32 s20, s38                                         // 000000009758: BE940026
	s_mov_b32 s21, s25                                         // 00000000975C: BE950019
	s_movk_i32 s38, 0x80                                       // 000000009760: B0260080
	v_or_b32_e32 v44, 0x80, v42                                // 000000009764: 285854FF 00000080
	s_mov_b32 s24, s10                                         // 00000000976C: BE98000A
	s_mov_b32 s25, s45                                         // 000000009770: BE99002D
	s_mov_b32 s19, s51                                         // 000000009774: BE930033
	s_mov_b32 s17, s53                                         // 000000009778: BE910035
	v_add_u32_e32 v11, 0x80, v11                               // 00000000977C: 681616FF 00000080
	buffer_load_dwordx4 v[26:29], v11, s[48:51], 0 offen       // 000000009784: E05C1000 800C1A0B
	s_waitcnt vmcnt(1)                                         // 00000000978C: BF8C0F71
	v_pk_mul_f32 v[68:69], v[10:11], v[14:15] op_sel_hi:[0,1]  // 000000009790: D3B14044 10021D0A
	v_pk_mul_f32 v[66:67], v[10:11], v[12:13] op_sel_hi:[0,1]  // 000000009798: D3B14042 1002190A
	v_cndmask_b32_e64 v17, 0, v9, s[6:7]                       // 0000000097A0: D1000011 001A1280
	v_cndmask_b32_e64 v16, 0, v8, s[6:7]                       // 0000000097A8: D1000010 001A1080
	v_cndmask_b32_e64 v15, 0, v7, s[6:7]                       // 0000000097B0: D100000F 001A0E80
	v_cndmask_b32_e64 v14, 0, v6, s[6:7]                       // 0000000097B8: D100000E 001A0C80
	v_cndmask_b32_e64 v13, 0, v5, s[4:5]                       // 0000000097C0: D100000D 00120A80
	v_cndmask_b32_e64 v12, 0, v4, s[4:5]                       // 0000000097C8: D100000C 00120880
	v_cndmask_b32_e64 v11, 0, v3, s[4:5]                       // 0000000097D0: D100000B 00120680
	v_cndmask_b32_e64 v10, 0, v2, s[4:5]                       // 0000000097D8: D100000A 00120480
	v_add_lshl_u32 v2, v31, s12, 2                             // 0000000097E0: D1FE0002 0208191F
	buffer_load_dword v79, v30, s[52:55], 0 offen offset:4     // 0000000097E8: E0501004 800D4F1E
	s_nop 0                                                    // 0000000097F0: BF800000
	buffer_load_dwordx4 v[30:33], v45, s[48:51], 0 offen offset:128// 0000000097F4: E05C1080 800C1E2D
	buffer_load_dword v83, v2, s[44:47], 0 offen               // 0000000097FC: E0501000 800B5302
	buffer_load_dword v82, v2, s[44:47], 0 offen offset:64     // 000000009804: E0501040 800B5202
	buffer_load_dword v81, v2, s[44:47], 0 offen offset:128    // 00000000980C: E0501080 800B5102
	buffer_load_dword v80, v2, s[44:47], 0 offen offset:192    // 000000009814: E05010C0 800B5002
	v_or_b32_e32 v40, 1, v40                                   // 00000000981C: 28505081
	v_cmp_gt_i32_e64 s[4:5], s14, v44                          // 000000009820: D0C40004 0002580E
	v_or_b32_e32 v39, 4, v39                                   // 000000009828: 284E4E84
	s_add_i32 s41, s41, -2                                     // 00000000982C: 8129C229
	v_or_b32_e32 v84, 1, v1                                    // 000000009830: 28A80281
	v_lshlrev_b32_e32 v38, 10, v38                             // 000000009834: 244C4C8A
	v_lshlrev_b32_e32 v85, 2, v43                              // 000000009838: 24AA5682
	s_lshl_b32 s44, s3, 8                                      // 00000000983C: 8E2C8803
	s_mul_i32 s45, s12, 12                                     // 000000009840: 922D8C0C
	s_lshl_b32 s42, s12, 3                                     // 000000009844: 8E2A830C
	s_add_i32 s43, s11, 12                                     // 000000009848: 812B8C0B
	v_or_b32_e32 v86, 0x180, v42                               // 00000000984C: 28AC54FF 00000180
	v_mul_lo_u32 v87, s15, v41                                 // 000000009854: D2850057 0002520F
	v_mov_b32_e32 v5, 0                                        // 00000000985C: 7E0A0280
	s_mov_b32 s15, 0xc0c0004                                   // 000000009860: BE8F00FF 0C0C0004
	v_mov_b32_e32 v88, 0xffffff80                              // 000000009868: 7EB002FF FFFFFF80
	v_mov_b32_e32 v4, 0                                        // 000000009870: 7E080280
	v_mov_b32_e32 v3, 0                                        // 000000009874: 7E060280
	v_mov_b32_e32 v2, 0                                        // 000000009878: 7E040280
	v_mov_b32_e32 v9, 0                                        // 00000000987C: 7E120280
	v_mov_b32_e32 v8, 0                                        // 000000009880: 7E100280
	v_mov_b32_e32 v7, 0                                        // 000000009884: 7E0E0280
	v_mov_b32_e32 v6, 0                                        // 000000009888: 7E0C0280
	ds_write_b128 v35, v[14:17]                                // 00000000988C: D9BE0000 00000E23
	v_xor_b32_e32 v17, v40, v75                                // 000000009894: 2A229728
	s_and_b64 s[36:37], s[4:5], vcc                            // 000000009898: 86A46A04
	s_and_b64 s[6:7], s[4:5], s[0:1]                           // 00000000989C: 86860004
	v_xor_b32_e32 v15, v39, v75                                // 0000000098A0: 2A1E9727
	v_sub_u32_e32 v36, v84, v36                                // 0000000098A4: 6A484954
	v_lshl_or_b32 v14, s2, 12, v38                             // 0000000098A8: D200000E 04991802
	s_add_i32 s5, s44, s45                                     // 0000000098B0: 81052D2C
	s_add_i32 s4, s44, s42                                     // 0000000098B4: 81042A2C
	v_sub_u32_e32 v16, v17, v78                                // 0000000098B8: 6A209D11
	v_sub_u32_e32 v17, v78, v17                                // 0000000098BC: 6A22234E
	v_sub_u32_e32 v15, v15, v37                                // 0000000098C0: 6A1E4B0F
	v_lshlrev_b32_e32 v89, 7, v36                              // 0000000098C4: 24B24887
	v_mul_lo_u32 v14, s56, v14                                 // 0000000098C8: D285000E 00021C38
	v_add_u32_e32 v90, -1, v36                                 // 0000000098D0: 68B448C1
	v_mov_b32_e32 v91, s5                                      // 0000000098D4: 7EB60205
	v_mov_b32_e32 v92, s4                                      // 0000000098D8: 7EB80204
	v_lshl_add_u32 v16, v16, 4, v35                            // 0000000098DC: D1FD0010 048D0910
	v_lshlrev_b32_e32 v15, 4, v15                              // 0000000098E4: 241E1E84
	v_or_b32_e32 v14, v14, v34                                 // 0000000098E8: 281C450E
	v_lshl_add_u32 v96, v17, 4, v16                            // 0000000098EC: D1FD0060 04410911
	ds_write_b128 v16, v[10:13] offset:128                     // 0000000098F4: D9BE0080 00000A10
	s_waitcnt lgkmcnt(0)                                       // 0000000098FC: BF8CC07F
	s_barrier                                                  // 000000009900: BF8A0000
	v_add_u32_e32 v77, v74, v15                                // 000000009904: 689A1F4A
	v_add_u32_e32 v93, 0xfffff800, v14                         // 000000009908: 68BA1CFF FFFFF800
	s_waitcnt vmcnt(6)                                         // 000000009910: BF8C0F76
	v_lshrrev_b64 v[70:71], 24, v[28:29]                       // 000000009914: D2900046 00023898
	v_lshrrev_b64 v[72:73], 24, v[26:27]                       // 00000000991C: D2900048 00023498
	v_lshrrev_b32_e32 v71, 24, v29                             // 000000009924: 208E3A98
	v_lshrrev_b32_e32 v73, 16, v29                             // 000000009928: 20923A90
	v_lshrrev_b32_e32 v94, 8, v29                              // 00000000992C: 20BC3A88
	v_lshrrev_b32_e32 v97, 16, v28                             // 000000009930: 20C23890
	v_lshrrev_b32_e32 v98, 8, v28                              // 000000009934: 20C43888
	v_lshrrev_b32_e32 v99, 24, v27                             // 000000009938: 20C63698
	v_lshrrev_b32_e32 v100, 16, v27                            // 00000000993C: 20C83690
	v_lshrrev_b32_e32 v101, 8, v27                             // 000000009940: 20CA3688
	v_lshrrev_b32_e32 v102, 16, v26                            // 000000009944: 20CC3490
	v_lshrrev_b32_e32 v103, 8, v26                             // 000000009948: 20CE3488
	v_mov_b32_e32 v13, 0                                       // 00000000994C: 7E1A0280
	v_mov_b32_e32 v12, 0                                       // 000000009950: 7E180280
	v_mov_b32_e32 v11, 0                                       // 000000009954: 7E160280
	v_mov_b32_e32 v10, 0                                       // 000000009958: 7E140280
	ds_read_b128 v[62:65], v74                                 // 00000000995C: D9FE0000 3E00004A
	ds_read_b128 v[58:61], v74 offset:2048                     // 000000009964: D9FE0800 3A00004A
	ds_read_b128 v[54:57], v77                                 // 00000000996C: D9FE0000 3600004D
	ds_read_b128 v[46:49], v77 offset:2048                     // 000000009974: D9FE0800 2E00004D
	ds_read_b128 v[50:53], v74 offset:4096                     // 00000000997C: D9FE1000 3200004A
	ds_read_b128 v[42:45], v74 offset:6144                     // 000000009984: D9FE1800 2A00004A
	ds_read_b128 v[38:41], v77 offset:4096                     // 00000000998C: D9FE1000 2600004D
	ds_read_b128 v[34:37], v77 offset:6144                     // 000000009994: D9FE1800 2200004D
	v_mov_b32_e32 v17, 0                                       // 00000000999C: 7E220280
	v_mov_b32_e32 v16, 0                                       // 0000000099A0: 7E200280
	v_mov_b32_e32 v15, 0                                       // 0000000099A4: 7E1E0280
	v_mov_b32_e32 v14, 0                                       // 0000000099A8: 7E1C0280
	v_add_u32_e32 v93, 0x1000, v93                             // 0000000099AC: 68BABAFF 00001000
	v_add_u32_e32 v95, 0xffffff80, v86                         // 0000000099B4: 68BEACFF FFFFFF80
	v_add_u32_e32 v105, v76, v86                               // 0000000099BC: 68D2AD4C
	s_waitcnt lgkmcnt(7)                                       // 0000000099C0: BF8CC77F
	v_mfma_f32_16x16x32_fp8_fp8 v[134:137], v[22:23], v[62:63], 0// 0000000099C4: D3F30086 02027D16
	s_waitcnt vmcnt(4)                                         // 0000000099CC: BF8C0F74
	v_cndmask_b32_e64 v125, 0, v33, s[36:37]                   // 0000000099D0: D100007D 00924280
	v_cndmask_b32_e64 v124, 0, v32, s[36:37]                   // 0000000099D8: D100007C 00924080
	v_cndmask_b32_e64 v123, 0, v31, s[36:37]                   // 0000000099E0: D100007B 00923E80
	s_waitcnt lgkmcnt(5)                                       // 0000000099E8: BF8CC57F
	v_mfma_f32_16x16x32_fp8_fp8 v[130:133], v[22:23], v[58:59], 0// 0000000099EC: D3F30082 02027516
	v_cndmask_b32_e64 v122, 0, v30, s[36:37]                   // 0000000099F4: D100007A 00923C80
	v_perm_b32 v59, v26, v103, s15                             // 0000000099FC: D1ED003B 003ECF1A
	v_perm_b32 v104, v102, v72, s15                            // 000000009A04: D1ED0068 003E9166
	s_waitcnt lgkmcnt(3)                                       // 000000009A0C: BF8CC37F
	v_mfma_f32_16x16x32_fp8_fp8 v[126:129], v[22:23], v[50:51], 0// 000000009A10: D3F3007E 02026516
	v_perm_b32 v51, v27, v101, s15                             // 000000009A18: D1ED0033 003ECB1B
	v_perm_b32 v58, v100, v99, s15                             // 000000009A20: D1ED003A 003EC764
	v_add_u32_e32 v72, v87, v86                                // 000000009A28: 6890AD57
	s_waitcnt lgkmcnt(1)                                       // 000000009A2C: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[118:121], v[22:23], v[42:43], 0// 000000009A30: D3F30076 02025516
	v_add_u32_e32 v22, 0xffffff80, v105                        // 000000009A38: 682CD2FF FFFFFF80
	buffer_load_dwordx4 v[114:117], v93, s[20:23], 0 offen     // 000000009A40: E05C1000 8005725D
	buffer_load_dwordx4 v[106:109], v93, s[20:23], 0 offen offset:1024// 000000009A48: E05C1400 80056A5D
	s_waitcnt lgkmcnt(0)                                       // 000000009A50: BF8CC07F
	s_barrier                                                  // 000000009A54: BF8A0000
	v_add_u32_e32 v23, 0xffffff80, v72                         // 000000009A58: 682E90FF FFFFFF80
	buffer_load_dwordx4 v[110:113], v22, s[28:31], 0 offen     // 000000009A60: E05C1000 80076E16
	buffer_load_dwordx4 v[100:103], v23, s[28:31], 0 offen     // 000000009A68: E05C1000 80076417
	v_perm_b32 v43, v28, v98, s15                              // 000000009A70: D1ED002B 003EC51C
	v_perm_b32 v63, v97, v70, s15                              // 000000009A78: D1ED003F 003E8D61
	v_mfma_f32_16x16x32_fp8_fp8 v[30:33], v[24:25], v[64:65], v[134:137]// 000000009A80: D3F3001E 061A8118
	v_perm_b32 v23, v29, v94, s15                              // 000000009A88: D1ED0017 003EBD1D
	v_perm_b32 v42, v73, v71, s15                              // 000000009A90: D1ED002A 003E8F49
	v_ashrrev_i32_e32 v22, 31, v84                             // 000000009A98: 222CA89F
	v_mfma_f32_16x16x32_fp8_fp8 v[26:29], v[24:25], v[60:61], v[130:133]// 000000009A9C: D3F3001A 060A7918
	v_add_u32_e32 v62, -1, v84                                 // 000000009AA4: 687CA8C1
	v_lshl_or_b32 v50, v104, 16, v59                           // 000000009AA8: D2000032 04ED2168
	v_lshl_or_b32 v51, v58, 16, v51                            // 000000009AB0: D2000033 04CD213A
	v_mfma_f32_16x16x32_fp8_fp8 v[58:61], v[24:25], v[52:53], v[126:129]// 000000009AB8: D3F3003A 05FA6918
	v_lshl_or_b32 v52, v63, 16, v43                            // 000000009AC0: D2000034 04AD213F
	v_lshl_or_b32 v53, v42, 16, v23                            // 000000009AC8: D2000035 045D212A
	ds_write_b128 v96, v[122:125]                              // 000000009AD0: D9BE0000 00007A60
	v_mfma_f32_16x16x32_fp8_fp8 v[42:45], v[24:25], v[44:45], v[118:121]// 000000009AD8: D3F3002A 05DA5918
	v_lshrrev_b32_e32 v23, 29, v22                             // 000000009AE0: 202E2C9D
	v_ashrrev_i32_e32 v22, 31, v62                             // 000000009AE4: 222C7C9F
	v_cmp_gt_i32_e64 s[4:5], s14, v95                          // 000000009AE8: D0C40004 0002BE0E
	v_mfma_f32_16x16x32_fp8_fp8 v[30:33], v[18:19], v[54:55], v[30:33]// 000000009AF0: D3F3001E 047A6D12
	v_cndmask_b32_e64 v50, 0, v50, s[6:7]                      // 000000009AF8: D1000032 001A6480
	v_cndmask_b32_e64 v51, 0, v51, s[6:7]                      // 000000009B00: D1000033 001A6680
	v_cndmask_b32_e64 v52, 0, v52, s[6:7]                      // 000000009B08: D1000034 001A6880
	v_mfma_f32_16x16x32_fp8_fp8 v[26:29], v[18:19], v[46:47], v[26:29]// 000000009B10: D3F3001A 046A5D12
	v_cndmask_b32_e64 v53, 0, v53, s[6:7]                      // 000000009B18: D1000035 001A6A80
	v_add_u32_e32 v47, v84, v23                                // 000000009B20: 685E2F54
	v_lshrrev_b32_e32 v46, 29, v22                             // 000000009B24: 205C2C9D
	v_mfma_f32_16x16x32_fp8_fp8 v[22:25], v[18:19], v[38:39], v[58:61]// 000000009B28: D3F30016 04EA4D12
	s_and_b64 s[6:7], vcc, s[4:5]                              // 000000009B30: 8686046A
	s_and_b64 s[4:5], s[0:1], s[4:5]                           // 000000009B34: 86840400
	v_and_b32_e32 v38, -8, v47                                 // 000000009B38: 264C5EC8
	v_mfma_f32_16x16x32_fp8_fp8 v[42:45], v[18:19], v[34:35], v[42:45]// 000000009B3C: D3F3002A 04AA4512
	v_add_u32_e32 v18, v62, v46                                // 000000009B44: 68245D3E
	v_sub_u32_e32 v19, v84, v38                                // 000000009B48: 6A264D54
	v_and_b32_e32 v18, -8, v18                                 // 000000009B4C: 262424C8
	v_mfma_f32_16x16x32_fp8_fp8 v[30:33], v[20:21], v[56:57], v[30:33]// 000000009B50: D3F3001E 047A7114
	v_xor_b32_e32 v94, v19, v75                                // 000000009B58: 2ABC9713
	v_sub_u32_e32 v19, v62, v18                                // 000000009B5C: 6A26253E
	v_sub_u32_e32 v18, v94, v78                                // 000000009B60: 6A249D5E
	v_mfma_f32_16x16x32_fp8_fp8 v[26:29], v[20:21], v[48:49], v[26:29]// 000000009B64: D3F3001A 046A6114
	v_xor_b32_e32 v78, v19, v75                                // 000000009B6C: 2A9C9713
	v_lshlrev_b32_e32 v19, 4, v18                              // 000000009B70: 24262484
	v_sub_u32_e32 v18, v78, v94                                // 000000009B74: 6A24BD4E
	v_mfma_f32_16x16x32_fp8_fp8 v[22:25], v[20:21], v[40:41], v[22:25]// 000000009B78: D3F30016 045A5114
	v_add3_u32 v104, v19, v89, v96                             // 000000009B80: D1FF0068 0582B313
	v_lshl_add_u32 v95, v18, 4, v88                            // 000000009B88: D1FD005F 05610912
	ds_write_b128 v104, v[50:53]                               // 000000009B90: D9BE0000 00003268
	v_mfma_f32_16x16x32_fp8_fp8 v[18:21], v[20:21], v[36:37], v[42:45]// 000000009B98: D3F30012 04AA4914
	v_fmac_f32_e32 v14, v30, v69                               // 000000009BA0: 761C8B1E
	v_fmac_f32_e32 v15, v31, v69                               // 000000009BA4: 761E8B1F
	v_fmac_f32_e32 v16, v32, v69                               // 000000009BA8: 76208B20
	v_fmac_f32_e32 v17, v33, v69                               // 000000009BAC: 76228B21
	v_fmac_f32_e32 v10, v26, v68                               // 000000009BB0: 7614891A
	v_fmac_f32_e32 v11, v27, v68                               // 000000009BB4: 7616891B
	v_fmac_f32_e32 v12, v28, v68                               // 000000009BB8: 7618891C
	v_fmac_f32_e32 v13, v29, v68                               // 000000009BBC: 761A891D
	v_fmac_f32_e32 v6, v22, v66                                // 000000009BC0: 760C8516
	v_fmac_f32_e32 v7, v23, v66                                // 000000009BC4: 760E8517
	v_fmac_f32_e32 v8, v24, v66                                // 000000009BC8: 76108518
	v_fmac_f32_e32 v9, v25, v66                                // 000000009BCC: 76128519
	v_fmac_f32_e32 v2, v18, v67                                // 000000009BD0: 76048712
	v_fmac_f32_e32 v3, v19, v67                                // 000000009BD4: 76068713
	v_fmac_f32_e32 v4, v20, v67                                // 000000009BD8: 76088714
	v_fmac_f32_e32 v5, v21, v67                                // 000000009BDC: 760A8715
	s_waitcnt lgkmcnt(0)                                       // 000000009BE0: BF8CC07F
	s_barrier                                                  // 000000009BE4: BF8A0000
	ds_read_b128 v[22:25], v74                                 // 000000009BE8: D9FE0000 1600004A
	ds_read_b128 v[52:55], v77                                 // 000000009BF0: D9FE0000 3400004D
	ds_read_b128 v[18:21], v74 offset:2048                     // 000000009BF8: D9FE0800 1200004A
	ds_read_b128 v[48:51], v77 offset:2048                     // 000000009C00: D9FE0800 3000004D
	ds_read_b128 v[56:59], v74 offset:4096                     // 000000009C08: D9FE1000 3800004A
	ds_read_b128 v[38:41], v77 offset:4096                     // 000000009C10: D9FE1000 2600004D
	ds_read_b128 v[42:45], v74 offset:6144                     // 000000009C18: D9FE1800 2A00004A
	ds_read_b128 v[34:37], v77 offset:6144                     // 000000009C20: D9FE1800 2200004D
	s_waitcnt vmcnt(3) lgkmcnt(7)                              // 000000009C28: BF8C0773
	v_mfma_f32_16x16x32_fp8_fp8 v[26:29], v[114:115], v[22:23], 0// 000000009C2C: D3F3001A 02022D72
	v_add_u32_e32 v22, v85, v92                                // 000000009C34: 682CB955
	v_mfma_f32_16x16x32_fp8_fp8 v[60:63], v[116:117], v[24:25], v[26:29]// 000000009C38: D3F3003C 046A3174
	buffer_load_dword v123, v22, s[24:27], 0 offen             // 000000009C40: E0501000 80067B16
	buffer_load_dword v122, v22, s[24:27], 0 offen offset:64   // 000000009C48: E0501040 80067A16
	buffer_load_dword v120, v22, s[24:27], 0 offen offset:128  // 000000009C50: E0501080 80067816
	buffer_load_dword v121, v22, s[24:27], 0 offen offset:192  // 000000009C58: E05010C0 80067916
	s_waitcnt lgkmcnt(5)                                       // 000000009C60: BF8CC57F
	v_mfma_f32_16x16x32_fp8_fp8 v[22:25], v[114:115], v[18:19], 0// 000000009C64: D3F30016 02022572
	s_add_i32 s36, s43, -4                                     // 000000009C6C: 8124C42B
	v_mov_b32_e32 v18, s36                                     // 000000009C70: 7E240224
	buffer_load_dword v118, v18, s[16:19], 0 offen             // 000000009C74: E0501000 80047612
	v_mfma_f32_16x16x32_fp8_fp8 v[64:67], v[116:117], v[20:21], v[22:25]// 000000009C7C: D3F30040 045A2974
	s_nop 2                                                    // 000000009C84: BF800002
	buffer_load_dwordx4 v[22:25], v93, s[20:23], 0 offen offset:2048// 000000009C88: E05C1800 8005165D
	buffer_load_dwordx4 v[18:21], v93, s[20:23], 0 offen offset:3072// 000000009C90: E05C1C00 8005125D
	s_waitcnt lgkmcnt(0)                                       // 000000009C98: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[96:99], v[114:115], v[56:57], 0// 000000009C9C: D3F30060 02027172
	s_barrier                                                  // 000000009CA4: BF8A0000
	v_mfma_f32_16x16x32_fp8_fp8 v[68:71], v[114:115], v[42:43], 0// 000000009CA8: D3F30044 02025572
	buffer_load_dwordx4 v[26:29], v72, s[28:31], 0 offen       // 000000009CB0: E05C1000 80071A48
	buffer_load_dwordx4 v[30:33], v105, s[28:31], 0 offen      // 000000009CB8: E05C1000 80071E69
	v_mul_f32_e32 v73, v83, v79                                // 000000009CC0: 0A929F53
	v_mfma_f32_16x16x32_fp8_fp8 v[56:59], v[116:117], v[58:59], v[96:99]// 000000009CC4: D3F30038 05827574
	v_mul_f32_e32 v72, v82, v79                                // 000000009CCC: 0A909F52
	v_mul_f32_e32 v114, v81, v79                               // 000000009CD0: 0AE49F51
	v_mul_f32_e32 v79, v80, v79                                // 000000009CD4: 0A9E9F50
	v_mfma_f32_16x16x32_fp8_fp8 v[44:47], v[116:117], v[44:45], v[68:71]// 000000009CD8: D3F3002C 05125974
	s_waitcnt vmcnt(10)                                        // 000000009CE0: BF8C0F7A
	s_nop 1                                                    // 000000009CE4: BF800001
	v_cndmask_b32_e64 v71, 0, v113, s[6:7]                     // 000000009CE8: D1000047 001AE280
	v_cndmask_b32_e64 v70, 0, v112, s[6:7]                     // 000000009CF0: D1000046 001AE080
	v_cndmask_b32_e64 v69, 0, v111, s[6:7]                     // 000000009CF8: D1000045 001ADE80
	v_mfma_f32_16x16x32_fp8_fp8 v[80:83], v[106:107], v[52:53], v[60:63]// 000000009D00: D3F30050 04F2696A
	v_cndmask_b32_e64 v68, 0, v110, s[6:7]                     // 000000009D08: D1000044 001ADC80
	s_waitcnt vmcnt(9)                                         // 000000009D10: BF8C0F79
	s_nop 0                                                    // 000000009D14: BF800000
	v_cndmask_b32_e64 v63, 0, v103, s[4:5]                     // 000000009D18: D100003F 0012CE80
	v_cndmask_b32_e64 v62, 0, v102, s[4:5]                     // 000000009D20: D100003E 0012CC80
	v_mfma_f32_16x16x32_fp8_fp8 v[64:67], v[106:107], v[48:49], v[64:67]// 000000009D28: D3F30040 0502616A
	v_cndmask_b32_e64 v61, 0, v101, s[4:5]                     // 000000009D30: D100003D 0012CA80
	v_cndmask_b32_e64 v60, 0, v100, s[4:5]                     // 000000009D38: D100003C 0012C880
	v_add_u32_e32 v42, v104, v95                               // 000000009D40: 6854BF68
	v_mfma_f32_16x16x32_fp8_fp8 v[56:59], v[106:107], v[38:39], v[56:59]// 000000009D44: D3F30038 04E24D6A
	v_sub_u32_e32 v38, v94, v78                                // 000000009D4C: 6A4C9D5E
	v_cmp_gt_i32_e64 s[4:5], s14, v86                          // 000000009D50: D0C40004 0002AC0E
	v_lshlrev_b32_e32 v104, 4, v38                             // 000000009D58: 24D04C84
	v_mfma_f32_16x16x32_fp8_fp8 v[52:55], v[108:109], v[54:55], v[80:83]// 000000009D5C: D3F30034 05426D6C
	s_and_b64 s[36:37], vcc, s[4:5]                            // 000000009D64: 86A4046A
	s_and_b64 s[6:7], s[0:1], s[4:5]                           // 000000009D68: 86860400
	ds_write_b128 v42, v[68:71]                                // 000000009D6C: D9BE0000 0000442A
	v_mfma_f32_16x16x32_fp8_fp8 v[48:51], v[108:109], v[50:51], v[64:67]// 000000009D74: D3F30030 0502656C
	v_add3_u32 v105, v104, s38, v42                            // 000000009D7C: D1FF0069 04A84D68
	ds_write_b128 v105, v[60:63]                               // 000000009D84: D9BE0000 00003C69
	v_add_u32_e32 v96, v105, v95                               // 000000009D8C: 68C0BF69
	v_mfma_f32_16x16x32_fp8_fp8 v[40:43], v[108:109], v[40:41], v[56:59]// 000000009D90: D3F30028 04E2516C
	v_fmac_f32_e32 v14, v52, v73                               // 000000009D98: 761C9334
	v_fmac_f32_e32 v15, v53, v73                               // 000000009D9C: 761E9335
	v_fmac_f32_e32 v16, v54, v73                               // 000000009DA0: 76209336
	v_fmac_f32_e32 v17, v55, v73                               // 000000009DA4: 76229337
	v_fmac_f32_e32 v10, v48, v72                               // 000000009DA8: 76149130
	v_fmac_f32_e32 v11, v49, v72                               // 000000009DAC: 76169131
	v_fmac_f32_e32 v12, v50, v72                               // 000000009DB0: 76189132
	v_fmac_f32_e32 v13, v51, v72                               // 000000009DB4: 761A9133
	v_fmac_f32_e32 v6, v40, v114                               // 000000009DB8: 760CE528
	v_fmac_f32_e32 v7, v41, v114                               // 000000009DBC: 760EE529
	s_waitcnt vmcnt(1)                                         // 000000009DC0: BF8C0F71
	v_lshrrev_b64 v[70:71], 24, v[28:29]                       // 000000009DC4: D2900046 00023898
	v_lshrrev_b64 v[72:73], 24, v[26:27]                       // 000000009DCC: D2900048 00023498
	v_lshrrev_b32_e32 v71, 24, v29                             // 000000009DD4: 208E3A98
	v_lshrrev_b32_e32 v73, 16, v29                             // 000000009DD8: 20923A90
	v_lshrrev_b32_e32 v94, 8, v29                              // 000000009DDC: 20BC3A88
	v_lshrrev_b32_e32 v97, 16, v28                             // 000000009DE0: 20C23890
	v_lshrrev_b32_e32 v98, 8, v28                              // 000000009DE4: 20C43888
	v_lshrrev_b32_e32 v99, 24, v27                             // 000000009DE8: 20C63698
	v_lshrrev_b32_e32 v100, 16, v27                            // 000000009DEC: 20C83690
	v_lshrrev_b32_e32 v101, 8, v27                             // 000000009DF0: 20CA3688
	v_lshrrev_b32_e32 v102, 16, v26                            // 000000009DF4: 20CC3490
	v_lshrrev_b32_e32 v103, 8, v26                             // 000000009DF8: 20CE3488
	v_fmac_f32_e32 v8, v42, v114                               // 000000009DFC: 7610E52A
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[106:107], v[34:35], v[44:47]// 000000009E00: D3F30026 04B2456A
	v_fmac_f32_e32 v9, v43, v114                               // 000000009E08: 7612E52B
	v_mfma_f32_16x16x32_fp8_fp8 v[34:37], v[108:109], v[36:37], v[38:41]// 000000009E0C: D3F30022 049A496C
	s_nop 6                                                    // 000000009E14: BF800006
	v_fmac_f32_e32 v2, v34, v79                                // 000000009E18: 76049F22
	v_fmac_f32_e32 v3, v35, v79                                // 000000009E1C: 76069F23
	v_fmac_f32_e32 v4, v36, v79                                // 000000009E20: 76089F24
	v_fmac_f32_e32 v5, v37, v79                                // 000000009E24: 760A9F25
	s_waitcnt lgkmcnt(0)                                       // 000000009E28: BF8CC07F
	s_barrier                                                  // 000000009E2C: BF8A0000
	ds_read_b128 v[62:65], v74                                 // 000000009E30: D9FE0000 3E00004A
	ds_read_b128 v[54:57], v77                                 // 000000009E38: D9FE0000 3600004D
	ds_read_b128 v[58:61], v74 offset:2048                     // 000000009E40: D9FE0800 3A00004A
	ds_read_b128 v[46:49], v77 offset:2048                     // 000000009E48: D9FE0800 2E00004D
	ds_read_b128 v[50:53], v74 offset:4096                     // 000000009E50: D9FE1000 3200004A
	ds_read_b128 v[38:41], v77 offset:4096                     // 000000009E58: D9FE1000 2600004D
	ds_read_b128 v[42:45], v74 offset:6144                     // 000000009E60: D9FE1800 2A00004A
	ds_read_b128 v[34:37], v77 offset:6144                     // 000000009E68: D9FE1800 2200004D
	v_add_u32_e32 v66, v85, v91                                // 000000009E70: 6884B755
	v_mov_b32_e32 v67, s43                                     // 000000009E74: 7E86022B
	buffer_load_dword v83, v66, s[24:27], 0 offen              // 000000009E78: E0501000 80065342
	buffer_load_dword v82, v66, s[24:27], 0 offen offset:64    // 000000009E80: E0501040 80065242
	buffer_load_dword v81, v66, s[24:27], 0 offen offset:128   // 000000009E88: E0501080 80065142
	buffer_load_dword v80, v66, s[24:27], 0 offen offset:192   // 000000009E90: E05010C0 80065042
	buffer_load_dword v79, v67, s[16:19], 0 offen              // 000000009E98: E0501000 80044F43
	v_pk_mul_f32 v[68:69], v[118:119], v[122:123] op_sel_hi:[0,1]// 000000009EA0: D3B14044 1002F576
	v_pk_mul_f32 v[66:67], v[118:119], v[120:121] op_sel_hi:[0,1]// 000000009EA8: D3B14042 1002F176
	s_add_i32 s40, s40, 2                                      // 000000009EB0: 81288228
	v_add_u32_e32 v84, v84, v90                                // 000000009EB4: 68A8B554
	v_add_u32_e32 v91, s42, v91                                // 000000009EB8: 68B6B62A
	v_add_u32_e32 v92, s42, v92                                // 000000009EBC: 68B8B82A
	s_add_i32 s43, s43, 8                                      // 000000009EC0: 812B882B
	s_andn2_b64 s[34:35], s[34:35], exec                       // 000000009EC4: 89A27E22
	s_and_b64 s[44:45], s[36:37], exec                         // 000000009EC8: 86AC7E24
	s_andn2_b64 s[4:5], s[10:11], exec                         // 000000009ECC: 89847E0A
	s_and_b64 s[10:11], s[6:7], exec                           // 000000009ED0: 868A7E06
	s_or_b64 s[34:35], s[34:35], s[44:45]                      // 000000009ED4: 87A22C22
	s_or_b64 s[10:11], s[4:5], s[10:11]                        // 000000009ED8: 878A0A04
	s_cmp_lt_i32 s40, s41                                      // 000000009EDC: BF042928
	v_add_u32_e32 v86, 0x100, v86                              // 000000009EE0: 68ACACFF 00000100
	s_cbranch_scc1 65200                                       // 000000009EE8: BF85FEB0 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE7ELi256ELi1ELi128ELi128ELi64ELi64ELi128ELi16ELi16ELi16ELi16ELi4ELi1ENS_8SequenceIJLi8ELi32ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi2ELi1ENSE_IJLi1ELi32ELi1ELi8EEEENSE_IJLi8EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0x6ac>
	v_add_u32_e32 v75, 0x1000, v93                             // 000000009EEC: 6896BAFF 00001000
	buffer_load_dwordx4 v[88:91], v75, s[20:23], 0 offen       // 000000009EF4: E05C1000 8005584B
	buffer_load_dwordx4 v[84:87], v75, s[20:23], 0 offen offset:1024// 000000009EFC: E05C1400 8005544B
	s_waitcnt lgkmcnt(0)                                       // 000000009F04: BF8CC07F
	s_barrier                                                  // 000000009F08: BF8A0000
	s_waitcnt vmcnt(7)                                         // 000000009F0C: BF8C0F77
	v_cndmask_b32_e64 v109, 0, v33, s[34:35]                   // 000000009F10: D100006D 008A4280
	v_cndmask_b32_e64 v108, 0, v32, s[34:35]                   // 000000009F18: D100006C 008A4080
	v_cndmask_b32_e64 v107, 0, v31, s[34:35]                   // 000000009F20: D100006B 008A3E80
	v_cndmask_b32_e64 v106, 0, v30, s[34:35]                   // 000000009F28: D100006A 008A3C80
	v_mfma_f32_16x16x32_fp8_fp8 v[30:33], v[22:23], v[62:63], 0// 000000009F30: D3F3001E 02027D16
	s_mov_b32 s0, 0xc0c0004                                    // 000000009F38: BE8000FF 0C0C0004
	v_perm_b32 v26, v26, v103, s0                              // 000000009F40: D1ED001A 0002CF1A
	v_perm_b32 v72, v102, v72, s0                              // 000000009F48: D1ED0048 00029166
	v_mfma_f32_16x16x32_fp8_fp8 v[62:65], v[24:25], v[64:65], v[30:33]// 000000009F50: D3F3003E 047A8118
	v_lshl_or_b32 v26, v72, 16, v26                            // 000000009F58: D200001A 04692148
	s_nop 1                                                    // 000000009F60: BF800001
	v_cndmask_b32_e64 v30, 0, v26, s[10:11]                    // 000000009F64: D100001E 002A3480
	v_perm_b32 v26, v27, v101, s0                              // 000000009F6C: D1ED001A 0002CB1B
	v_mfma_f32_16x16x32_fp8_fp8 v[62:65], v[18:19], v[54:55], v[62:65]// 000000009F74: D3F3003E 04FA6D12
	v_perm_b32 v27, v100, v99, s0                              // 000000009F7C: D1ED001B 0002C764
	v_lshl_or_b32 v26, v27, 16, v26                            // 000000009F84: D200001A 0469211B
	v_cndmask_b32_e64 v31, 0, v26, s[10:11]                    // 000000009F8C: D100001F 002A3480
	v_mfma_f32_16x16x32_fp8_fp8 v[54:57], v[20:21], v[56:57], v[62:65]// 000000009F94: D3F30036 04FA7114
	v_perm_b32 v26, v28, v98, s0                               // 000000009F9C: D1ED001A 0002C51C
	v_perm_b32 v27, v97, v70, s0                               // 000000009FA4: D1ED001B 00028D61
	v_lshl_or_b32 v26, v27, 16, v26                            // 000000009FAC: D200001A 0469211B
	v_mfma_f32_16x16x32_fp8_fp8 v[62:65], v[22:23], v[58:59], 0// 000000009FB4: D3F3003E 02027516
	v_cndmask_b32_e64 v32, 0, v26, s[10:11]                    // 000000009FBC: D1000020 002A3480
	v_perm_b32 v33, v29, v94, s0                               // 000000009FC4: D1ED0021 0002BD1D
	v_perm_b32 v58, v73, v71, s0                               // 000000009FCC: D1ED003A 00028F49
	v_mfma_f32_16x16x32_fp8_fp8 v[26:29], v[24:25], v[60:61], v[62:65]// 000000009FD4: D3F3001A 04FA7918
	v_lshl_or_b32 v33, v58, 16, v33                            // 000000009FDC: D2000021 0485213A
	v_cndmask_b32_e64 v33, 0, v33, s[10:11]                    // 000000009FE4: D1000021 002A4280
	v_add_u32_e32 v58, v105, v95                               // 000000009FEC: 6874BF69
	v_mfma_f32_16x16x32_fp8_fp8 v[26:29], v[18:19], v[46:47], v[26:29]// 000000009FF0: D3F3001A 046A5D12
	ds_write_b128 v58, v[106:109]                              // 000000009FF8: D9BE0000 00006A3A
	v_add_u32_e32 v46, v58, v104                               // 00000000A000: 685CD13A
	ds_write_b128 v46, v[30:33] offset:128                     // 00000000A004: D9BE0080 00001E2E
	v_mfma_f32_16x16x32_fp8_fp8 v[28:31], v[20:21], v[48:49], v[26:29]// 00000000A00C: D3F3001C 046A6114
	v_fmac_f32_e32 v14, v54, v69                               // 00000000A014: 761C8B36
	v_fmac_f32_e32 v15, v55, v69                               // 00000000A018: 761E8B37
	v_mfma_f32_16x16x32_fp8_fp8 v[46:49], v[22:23], v[50:51], 0// 00000000A01C: D3F3002E 02026516
	v_fmac_f32_e32 v16, v56, v69                               // 00000000A024: 76208B38
	v_mfma_f32_16x16x32_fp8_fp8 v[46:49], v[24:25], v[52:53], v[46:49]// 00000000A028: D3F3002E 04BA6918
	v_fmac_f32_e32 v17, v57, v69                               // 00000000A030: 76228B39
	s_nop 0                                                    // 00000000A034: BF800000
	v_fmac_f32_e32 v10, v28, v68                               // 00000000A038: 7614891C
	v_mfma_f32_16x16x32_fp8_fp8 v[46:49], v[18:19], v[38:39], v[46:49]// 00000000A03C: D3F3002E 04BA4D12
	v_fmac_f32_e32 v11, v29, v68                               // 00000000A044: 7616891D
	v_mfma_f32_16x16x32_fp8_fp8 v[26:29], v[20:21], v[40:41], v[46:49]// 00000000A048: D3F3001A 04BA5114
	v_fmac_f32_e32 v12, v30, v68                               // 00000000A050: 7618891E
	v_fmac_f32_e32 v13, v31, v68                               // 00000000A054: 761A891F
	v_mfma_f32_16x16x32_fp8_fp8 v[30:33], v[22:23], v[42:43], 0// 00000000A058: D3F3001E 02025516
	s_nop 3                                                    // 00000000A060: BF800003
	v_fmac_f32_e32 v6, v26, v66                                // 00000000A064: 760C851A
	v_mfma_f32_16x16x32_fp8_fp8 v[22:25], v[24:25], v[44:45], v[30:33]// 00000000A068: D3F30016 047A5918
	v_fmac_f32_e32 v7, v27, v66                                // 00000000A070: 760E851B
	v_fmac_f32_e32 v8, v28, v66                                // 00000000A074: 7610851C
	v_mfma_f32_16x16x32_fp8_fp8 v[22:25], v[18:19], v[34:35], v[22:25]// 00000000A078: D3F30016 045A4512
	v_fmac_f32_e32 v9, v29, v66                                // 00000000A080: 7612851D
	v_mfma_f32_16x16x32_fp8_fp8 v[18:21], v[20:21], v[36:37], v[22:25]// 00000000A084: D3F30012 045A4914
	s_nop 6                                                    // 00000000A08C: BF800006
	v_fmac_f32_e32 v2, v18, v67                                // 00000000A090: 76048712
	v_fmac_f32_e32 v3, v19, v67                                // 00000000A094: 76068713
	v_fmac_f32_e32 v4, v20, v67                                // 00000000A098: 76088714
	v_fmac_f32_e32 v5, v21, v67                                // 00000000A09C: 760A8715
	s_waitcnt lgkmcnt(0)                                       // 00000000A0A0: BF8CC07F
	s_barrier                                                  // 00000000A0A4: BF8A0000
	ds_read_b128 v[24:27], v74                                 // 00000000A0A8: D9FE0000 1800004A
	ds_read_b128 v[18:21], v74 offset:2048                     // 00000000A0B0: D9FE0800 1200004A
	s_waitcnt vmcnt(1) lgkmcnt(1)                              // 00000000A0B8: BF8C0171
	v_mfma_f32_16x16x32_fp8_fp8 v[28:31], v[88:89], v[24:25], 0// 00000000A0BC: D3F3001C 02023158
	s_waitcnt lgkmcnt(0)                                       // 00000000A0C4: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[22:25], v[88:89], v[18:19], 0// 00000000A0C8: D3F30016 02022558
	v_mfma_f32_16x16x32_fp8_fp8 v[28:31], v[90:91], v[26:27], v[28:31]// 00000000A0D0: D3F3001C 0472355A
	v_mfma_f32_16x16x32_fp8_fp8 v[32:35], v[90:91], v[20:21], v[22:25]// 00000000A0D8: D3F30020 045A295A
	s_nop 4                                                    // 00000000A0E0: BF800004
	ds_read_b128 v[24:27], v77                                 // 00000000A0E4: D9FE0000 1800004D
	ds_read_b128 v[18:21], v77 offset:2048                     // 00000000A0EC: D9FE0800 1200004D
	s_waitcnt vmcnt(0) lgkmcnt(1)                              // 00000000A0F4: BF8C0170
	v_mfma_f32_16x16x32_fp8_fp8 v[28:31], v[84:85], v[24:25], v[28:31]// 00000000A0F8: D3F3001C 04723154
	s_mul_i32 s6, s33, s39                                     // 00000000A100: 92062721
	v_mul_f32_e32 v49, v83, v79                                // 00000000A104: 0A629F53
	s_waitcnt lgkmcnt(0)                                       // 00000000A108: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[22:25], v[84:85], v[18:19], v[32:35]// 00000000A10C: D3F30016 04822554
	v_mul_f32_e32 v48, v82, v79                                // 00000000A114: 0A609F52
	v_mul_f32_e32 v47, v81, v79                                // 00000000A118: 0A5E9F51
	v_mul_f32_e32 v46, v80, v79                                // 00000000A11C: 0A5C9F50
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[86:87], v[26:27], v[28:31]// 00000000A120: D3F30026 04723556
	s_nop 6                                                    // 00000000A128: BF800006
	v_fmac_f32_e32 v14, v38, v49                               // 00000000A12C: 761C6326
	ds_read_b128 v[42:45], v74 offset:4096                     // 00000000A130: D9FE1000 2A00004A
	ds_read_b128 v[28:31], v74 offset:6144                     // 00000000A138: D9FE1800 1C00004A
	v_mfma_f32_16x16x32_fp8_fp8 v[32:35], v[86:87], v[20:21], v[22:25]// 00000000A140: D3F30020 045A2956
	s_nop 2                                                    // 00000000A148: BF800002
	ds_read_b128 v[22:25], v77 offset:4096                     // 00000000A14C: D9FE1000 1600004D
	ds_read_b128 v[18:21], v77 offset:6144                     // 00000000A154: D9FE1800 1200004D
	v_fmac_f32_e32 v15, v39, v49                               // 00000000A15C: 761E6327
	s_waitcnt lgkmcnt(3)                                       // 00000000A160: BF8CC37F
	v_mfma_f32_16x16x32_fp8_fp8 v[36:39], v[88:89], v[42:43], 0// 00000000A164: D3F30024 02025558
	v_fmac_f32_e32 v16, v40, v49                               // 00000000A16C: 76206328
	v_mfma_f32_16x16x32_fp8_fp8 v[36:39], v[90:91], v[44:45], v[36:39]// 00000000A170: D3F30024 0492595A
	v_fmac_f32_e32 v17, v41, v49                               // 00000000A178: 76226329
	v_fmac_f32_e32 v10, v32, v48                               // 00000000A17C: 76146120
	s_waitcnt lgkmcnt(1)                                       // 00000000A180: BF8CC17F
	v_mfma_f32_16x16x32_fp8_fp8 v[36:39], v[84:85], v[22:23], v[36:39]// 00000000A184: D3F30024 04922D54
	v_fmac_f32_e32 v11, v33, v48                               // 00000000A18C: 76166121
	v_mfma_f32_16x16x32_fp8_fp8 v[24:27], v[86:87], v[24:25], v[36:39]// 00000000A190: D3F30018 04923156
	v_fmac_f32_e32 v12, v34, v48                               // 00000000A198: 76186122
	v_fmac_f32_e32 v13, v35, v48                               // 00000000A19C: 761A6123
	v_mfma_f32_16x16x32_fp8_fp8 v[32:35], v[88:89], v[28:29], 0// 00000000A1A0: D3F30020 02023958
	s_nop 3                                                    // 00000000A1A8: BF800003
	v_fmac_f32_e32 v6, v24, v47                                // 00000000A1AC: 760C5F18
	v_mfma_f32_16x16x32_fp8_fp8 v[28:31], v[90:91], v[30:31], v[32:35]// 00000000A1B0: D3F3001C 04823D5A
	v_fmac_f32_e32 v7, v25, v47                                // 00000000A1B8: 760E5F19
	v_fmac_f32_e32 v8, v26, v47                                // 00000000A1BC: 76105F1A
	s_waitcnt lgkmcnt(0)                                       // 00000000A1C0: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[22:25], v[84:85], v[18:19], v[28:31]// 00000000A1C4: D3F30016 04722554
	v_fmac_f32_e32 v9, v27, v47                                // 00000000A1CC: 76125F1B
	v_mfma_f32_16x16x32_fp8_fp8 v[18:21], v[86:87], v[20:21], v[22:25]// 00000000A1D0: D3F30012 045A2956
	s_nop 6                                                    // 00000000A1D8: BF800006
	v_fmac_f32_e32 v2, v18, v46                                // 00000000A1DC: 76045D12
	v_fmac_f32_e32 v3, v19, v46                                // 00000000A1E0: 76065D13
	v_fmac_f32_e32 v4, v20, v46                                // 00000000A1E4: 76085D14
	v_fmac_f32_e32 v5, v21, v46                                // 00000000A1E8: 760A5D15
	v_and_b32_e32 v19, 60, v1                                  // 00000000A1EC: 262602BC
	v_lshrrev_b32_e32 v18, 3, v0                               // 00000000A1F0: 20240083
	v_lshlrev_b32_e32 v1, 3, v0                                // 00000000A1F4: 24020083
	v_and_b32_e32 v1, 56, v1                                   // 00000000A1F8: 260202B8
	s_waitcnt lgkmcnt(0)                                       // 00000000A1FC: BF8CC07F
	s_barrier                                                  // 00000000A200: BF8A0000
	v_lshlrev_b32_e32 v0, 8, v0                                // 00000000A204: 24000088
	v_and_b32_e32 v0, 0xf00, v0                                // 00000000A208: 260000FF 00000F00
	v_lshl_or_b32 v0, v19, 2, v0                               // 00000000A210: D2000000 04010513
	ds_write_b128 v0, v[14:17]                                 // 00000000A218: D9BE0000 00000E00
	ds_write_b128 v0, v[10:13] offset:4096                     // 00000000A220: D9BE1000 00000A00
	s_waitcnt lgkmcnt(0)                                       // 00000000A228: BF8CC07F
	s_barrier                                                  // 00000000A22C: BF8A0000
	v_lshlrev_b32_e32 v10, 2, v1                               // 00000000A230: 24140282
	v_lshl_or_b32 v20, v18, 8, v10                             // 00000000A234: D2000014 04291112
	ds_read_b128 v[14:17], v20                                 // 00000000A23C: D9FE0000 0E000014
	ds_read_b128 v[10:13], v20 offset:16                       // 00000000A244: D9FE0010 0A000014
	s_add_i32 s6, s6, s13                                      // 00000000A24C: 81060D06
	v_lshl_or_b32 v1, s2, 6, v1                                // 00000000A250: D2000001 04050C02
	v_lshl_or_b32 v19, s3, 6, v18                              // 00000000A258: D2000013 04490C03
	v_mul_lo_u32 v21, v19, s39                                 // 00000000A260: D2850015 00004F13
	s_waitcnt lgkmcnt(0)                                       // 00000000A268: BF8CC07F
	v_bfe_u32 v28, v12, 16, 1                                  // 00000000A26C: D1C8001C 0205210C
	v_bfe_u32 v27, v13, 16, 1                                  // 00000000A274: D1C8001B 0205210D
	v_bfe_u32 v26, v10, 16, 1                                  // 00000000A27C: D1C8001A 0205210A
	v_bfe_u32 v25, v11, 16, 1                                  // 00000000A284: D1C80019 0205210B
	v_bfe_u32 v24, v16, 16, 1                                  // 00000000A28C: D1C80018 02052110
	v_bfe_u32 v23, v17, 16, 1                                  // 00000000A294: D1C80017 02052111
	v_bfe_u32 v22, v14, 16, 1                                  // 00000000A29C: D1C80016 0205210E
	v_bfe_u32 v18, v15, 16, 1                                  // 00000000A2A4: D1C80012 0205210F
	s_movk_i32 s5, 0x7fff                                      // 00000000A2AC: B0057FFF
	v_add3_u32 v18, v15, v18, s5                               // 00000000A2B0: D1FF0012 0016250F
	v_add3_u32 v22, v14, v22, s5                               // 00000000A2B8: D1FF0016 00162D0E
	v_add3_u32 v23, v17, v23, s5                               // 00000000A2C0: D1FF0017 00162F11
	v_add3_u32 v24, v16, v24, s5                               // 00000000A2C8: D1FF0018 00163110
	v_add3_u32 v25, v11, v25, s5                               // 00000000A2D0: D1FF0019 0016330B
	v_add3_u32 v26, v10, v26, s5                               // 00000000A2D8: D1FF001A 0016350A
	v_add3_u32 v27, v13, v27, s5                               // 00000000A2E0: D1FF001B 0016370D
	v_add3_u32 v28, v12, v28, s5                               // 00000000A2E8: D1FF001C 0016390C
	v_lshrrev_b32_e32 v29, 16, v28                             // 00000000A2F0: 203A3890
	v_lshrrev_b32_e32 v28, 16, v27                             // 00000000A2F4: 20383690
	v_lshrrev_b32_e32 v27, 16, v26                             // 00000000A2F8: 20363490
	v_lshrrev_b32_e32 v26, 16, v25                             // 00000000A2FC: 20343290
	v_lshrrev_b32_e32 v25, 16, v24                             // 00000000A300: 20323090
	v_lshrrev_b32_e32 v24, 16, v23                             // 00000000A304: 20302E90
	v_lshrrev_b32_e32 v23, 16, v22                             // 00000000A308: 202E2C90
	v_lshrrev_b32_e32 v22, 16, v18                             // 00000000A30C: 202C2490
	v_mov_b32_e32 v18, 0x7fc0                                  // 00000000A310: 7E2402FF 00007FC0
	v_cmp_o_f32_e32 vcc, v12, v12                              // 00000000A318: 7C8E190C
	s_nop 1                                                    // 00000000A31C: BF800001
	v_cndmask_b32_e32 v12, v18, v29, vcc                       // 00000000A320: 00183B12
	v_cmp_o_f32_e32 vcc, v13, v13                              // 00000000A324: 7C8E1B0D
	s_nop 1                                                    // 00000000A328: BF800001
	v_cndmask_b32_e32 v13, v18, v28, vcc                       // 00000000A32C: 001A3912
	s_mov_b32 s4, 0x5040100                                    // 00000000A330: BE8400FF 05040100
	v_perm_b32 v13, v13, v12, s4                               // 00000000A338: D1ED000D 0012190D
	v_cmp_o_f32_e32 vcc, v10, v10                              // 00000000A340: 7C8E150A
	s_nop 1                                                    // 00000000A344: BF800001
	v_cndmask_b32_e32 v10, v18, v27, vcc                       // 00000000A348: 00143712
	v_cmp_o_f32_e32 vcc, v11, v11                              // 00000000A34C: 7C8E170B
	s_nop 1                                                    // 00000000A350: BF800001
	v_cndmask_b32_e32 v11, v18, v26, vcc                       // 00000000A354: 00163512
	v_perm_b32 v12, v11, v10, s4                               // 00000000A358: D1ED000C 0012150B
	v_cmp_o_f32_e32 vcc, v16, v16                              // 00000000A360: 7C8E2110
	s_nop 1                                                    // 00000000A364: BF800001
	v_cndmask_b32_e32 v10, v18, v25, vcc                       // 00000000A368: 00143312
	v_cmp_o_f32_e32 vcc, v17, v17                              // 00000000A36C: 7C8E2311
	s_nop 1                                                    // 00000000A370: BF800001
	v_cndmask_b32_e32 v11, v18, v24, vcc                       // 00000000A374: 00163112
	v_perm_b32 v11, v11, v10, s4                               // 00000000A378: D1ED000B 0012150B
	v_cmp_o_f32_e32 vcc, v14, v14                              // 00000000A380: 7C8E1D0E
	s_nop 1                                                    // 00000000A384: BF800001
	v_cndmask_b32_e32 v10, v18, v23, vcc                       // 00000000A388: 00142F12
	v_cmp_o_f32_e32 vcc, v15, v15                              // 00000000A38C: 7C8E1F0F
	s_nop 1                                                    // 00000000A390: BF800001
	v_cndmask_b32_e32 v14, v18, v22, vcc                       // 00000000A394: 001C2D12
	v_perm_b32 v10, v14, v10, s4                               // 00000000A398: D1ED000A 0012150E
	v_cmp_gt_i32_e64 s[0:1], s13, v1                           // 00000000A3A0: D0C40000 0002020D
	v_cmp_gt_i32_e32 vcc, s12, v19                             // 00000000A3A8: 7D88260C
	s_lshl_b32 s10, s6, 1                                      // 00000000A3AC: 8E0A8106
	s_and_b32 s9, s9, 0xffff                                   // 00000000A3B0: 8609FF09 0000FFFF
	s_mov_b32 s11, 0x20000                                     // 00000000A3B8: BE8B00FF 00020000
	v_add_lshl_u32 v14, v21, v1, 1                             // 00000000A3C0: D1FE000E 02060315
	v_bfrev_b32_e32 v15, 1                                     // 00000000A3C8: 7E1E5881
	s_and_b64 s[2:3], vcc, s[0:1]                              // 00000000A3CC: 8682006A
	v_cndmask_b32_e64 v1, v15, 0, s[2:3]                       // 00000000A3D0: D1000001 0009010F
	v_add_u32_e32 v1, v1, v14                                  // 00000000A3D8: 68021D01
	buffer_store_dwordx4 v[10:13], v1, s[8:11], 0 offen        // 00000000A3DC: E07C1000 80020A01
	s_waitcnt lgkmcnt(0)                                       // 00000000A3E4: BF8CC07F
	s_barrier                                                  // 00000000A3E8: BF8A0000
	ds_write_b128 v0, v[6:9]                                   // 00000000A3EC: D9BE0000 00000600
	ds_write_b128 v0, v[2:5] offset:4096                       // 00000000A3F4: D9BE1000 00000200
	s_waitcnt lgkmcnt(0)                                       // 00000000A3FC: BF8CC07F
	s_barrier                                                  // 00000000A400: BF8A0000
	ds_read_b128 v[0:3], v20 offset:16                         // 00000000A404: D9FE0010 00000014
	ds_read_b128 v[4:7], v20                                   // 00000000A40C: D9FE0000 04000014
	v_or_b32_e32 v8, 32, v19                                   // 00000000A414: 281026A0
	s_waitcnt lgkmcnt(1)                                       // 00000000A418: BF8CC17F
	v_bfe_u32 v19, v2, 16, 1                                   // 00000000A41C: D1C80013 02052102
	v_bfe_u32 v17, v3, 16, 1                                   // 00000000A424: D1C80011 02052103
	v_bfe_u32 v16, v0, 16, 1                                   // 00000000A42C: D1C80010 02052100
	v_bfe_u32 v13, v1, 16, 1                                   // 00000000A434: D1C8000D 02052101
	s_waitcnt lgkmcnt(0)                                       // 00000000A43C: BF8CC07F
	v_bfe_u32 v12, v6, 16, 1                                   // 00000000A440: D1C8000C 02052106
	v_bfe_u32 v11, v7, 16, 1                                   // 00000000A448: D1C8000B 02052107
	v_bfe_u32 v10, v4, 16, 1                                   // 00000000A450: D1C8000A 02052104
	v_bfe_u32 v9, v5, 16, 1                                    // 00000000A458: D1C80009 02052105
	v_add3_u32 v9, v5, v9, s5                                  // 00000000A460: D1FF0009 00161305
	v_add3_u32 v10, v4, v10, s5                                // 00000000A468: D1FF000A 00161504
	v_add3_u32 v11, v7, v11, s5                                // 00000000A470: D1FF000B 00161707
	v_add3_u32 v12, v6, v12, s5                                // 00000000A478: D1FF000C 00161906
	v_add3_u32 v13, v1, v13, s5                                // 00000000A480: D1FF000D 00161B01
	v_add3_u32 v16, v0, v16, s5                                // 00000000A488: D1FF0010 00162100
	v_add3_u32 v17, v3, v17, s5                                // 00000000A490: D1FF0011 00162303
	v_add3_u32 v19, v2, v19, s5                                // 00000000A498: D1FF0013 00162702
	v_cmp_o_f32_e32 vcc, v2, v2                                // 00000000A4A0: 7C8E0502
	s_nop 1                                                    // 00000000A4A4: BF800001
	v_cndmask_b32_sdwa v2, v18, v19, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000000A4A8: 000426F9 05060612
	v_cmp_o_f32_e32 vcc, v3, v3                                // 00000000A4B0: 7C8E0703
	s_nop 1                                                    // 00000000A4B4: BF800001
	v_cndmask_b32_sdwa v3, v18, v17, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000000A4B8: 000622F9 05060612
	v_perm_b32 v3, v3, v2, s4                                  // 00000000A4C0: D1ED0003 00120503
	v_cmp_o_f32_e32 vcc, v0, v0                                // 00000000A4C8: 7C8E0100
	s_nop 1                                                    // 00000000A4CC: BF800001
	v_cndmask_b32_sdwa v0, v18, v16, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000000A4D0: 000020F9 05060612
	v_cmp_o_f32_e32 vcc, v1, v1                                // 00000000A4D8: 7C8E0301
	s_nop 1                                                    // 00000000A4DC: BF800001
	v_cndmask_b32_sdwa v1, v18, v13, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000000A4E0: 00021AF9 05060612
	v_perm_b32 v2, v1, v0, s4                                  // 00000000A4E8: D1ED0002 00120101
	v_cmp_o_f32_e32 vcc, v6, v6                                // 00000000A4F0: 7C8E0D06
	s_nop 1                                                    // 00000000A4F4: BF800001
	v_cndmask_b32_sdwa v0, v18, v12, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000000A4F8: 000018F9 05060612
	v_cmp_o_f32_e32 vcc, v7, v7                                // 00000000A500: 7C8E0F07
	s_nop 1                                                    // 00000000A504: BF800001
	v_cndmask_b32_sdwa v1, v18, v11, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000000A508: 000216F9 05060612
	v_perm_b32 v1, v1, v0, s4                                  // 00000000A510: D1ED0001 00120101
	v_cmp_o_f32_e32 vcc, v4, v4                                // 00000000A518: 7C8E0904
	s_nop 1                                                    // 00000000A51C: BF800001
	v_cndmask_b32_sdwa v0, v18, v10, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000000A520: 000014F9 05060612
	v_cmp_o_f32_e32 vcc, v5, v5                                // 00000000A528: 7C8E0B05
	s_nop 1                                                    // 00000000A52C: BF800001
	v_cndmask_b32_sdwa v4, v18, v9, vcc dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:DWORD src1_sel:WORD_1// 00000000A530: 000812F9 05060612
	v_perm_b32 v0, v4, v0, s4                                  // 00000000A538: D1ED0000 00120104
	v_cmp_gt_i32_e32 vcc, s12, v8                              // 00000000A540: 7D88100C
	s_lshl_b32 s2, s39, 6                                      // 00000000A544: 8E028627
	s_and_b64 s[0:1], s[0:1], vcc                              // 00000000A548: 86806A00
	v_cndmask_b32_e64 v4, v15, 0, s[0:1]                       // 00000000A54C: D1000004 0001010F
	v_add3_u32 v4, v14, s2, v4                                 // 00000000A554: D1FF0004 0410050E
	buffer_store_dwordx4 v[0:3], v4, s[8:11], 0 offen          // 00000000A55C: E07C1000 80020004
	s_endpgm                                                   // 00000000A564: BF810000
		...
